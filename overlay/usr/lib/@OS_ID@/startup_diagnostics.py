"""Read-only boot, systemd startup, mount and autostart diagnostics."""
import configparser, os, re, shutil, subprocess

def _run(args, timeout=6):
    try:
        r=subprocess.run(args,capture_output=True,text=True,timeout=timeout,check=False,env={**os.environ,"LC_ALL":"C"})
        return {"returncode":r.returncode,"stdout":r.stdout[:16000],"stderr":r.stderr[:1200]}
    except (OSError,subprocess.TimeoutExpired) as exc:
        return {"returncode":None,"stdout":"","stderr":type(exc).__name__}

def _failed_units(result):
    if not isinstance(result,dict) or result.get("returncode")!=0: return None
    return sorted({f[0][:160] for line in result.get("stdout","").splitlines() if (f:=line.split()) and f[0].endswith((".service",".mount",".socket",".timer",".path",".target"))})[:40]

def _boot_duration(text):
    # "= 39.5s", but a slow start is "= 1min 32.164s"
    m=re.search(r"Startup finished in .*?=\s*(?:(\d+)h\s*)?(?:(\d+)min\s*)?(\d+(?:\.\d+)?)s",text or "")
    return int(m.group(1) or 0)*3600+int(m.group(2) or 0)*60+float(m.group(3)) if m else None

def _slow_units(text,limit=8):
    out=[]
    for line in (text or "").splitlines():
        f=line.split()
        if len(f)>=2 and f[-1].endswith((".service",".scope")): out.append({"duration":" ".join(f[:-1])[:40],"unit":f[-1][:160]})
        if len(out)>=limit: break
    return out

def _bootloader_inventory():
    grub="/boot/grub/grub.cfg"
    try: grub_present=os.path.isfile(grub) and not os.path.islink(grub)
    except OSError: grub_present=False
    b=_run(["bootctl","is-installed"],4) if shutil.which("bootctl") else {"returncode":None}
    return {"grub_config_present":grub_present,"systemd_boot_installed":b["returncode"]==0,"query_available":shutil.which("bootctl") is not None or grub_present}

def desktop_autostart_inventory(directories=None):
    """Inventory desktop autostart entries without executing their commands."""
    if directories is None:
        directories = [
            (os.path.expanduser("~/.config/autostart"), "User"),
            ("/etc/xdg/autostart", "System"),
            ("/usr/share/xdg/autostart", "System"),
        ]
    entries=[]; seen=set()
    for directory,scope in directories:
        try: names=sorted(os.listdir(directory))
        except OSError: continue
        for filename in names:
            if len(entries)>=80: break
            if not filename.endswith(".desktop") or not re.fullmatch(r"[A-Za-z0-9_.+-]{1,180}\.desktop",filename): continue
            if filename in seen: continue
            path=os.path.join(directory,filename)
            try:
                if os.path.islink(path) or not os.path.isfile(path) or os.path.getsize(path)>32768: continue
                parser=configparser.ConfigParser(interpolation=None,strict=False)
                parser.optionxform=str
                with open(path,encoding="utf-8",errors="replace") as stream:
                    parser.read_file(stream)
                data=parser["Desktop Entry"]
            except (OSError,ValueError,KeyError,configparser.Error):
                continue
            seen.add(filename)
            hidden=data.get("Hidden","false").strip().lower()=="true"
            gnome_enabled=data.get("X-GNOME-Autostart-enabled","true").strip().lower()!="false"
            name=(data.get("Name") or filename[:-8]).replace("\n"," ").strip()[:120]
            try_exec=(data.get("TryExec") or "").strip()
            missing_try_exec=bool(try_exec and shutil.which(try_exec) is None)
            entries.append({"name":name or filename[:-8],"filename":filename,"scope":scope,
                            "enabled":not hidden and gnome_enabled,
                            "hidden":hidden,"try_exec_missing":missing_try_exec})
    return entries[:80]



def _timer_units(result):
    """Return bounded timer unit names and activation targets, never command lines."""
    if not isinstance(result,dict) or result.get("returncode")!=0: return None
    units=[]
    for line in result.get("stdout","").splitlines():
        fields=line.split()
        if len(fields)<2: continue
        unit=next((x for x in fields if x.endswith(".timer")),None)
        if not unit or not re.fullmatch(r"[A-Za-z0-9_.@:-]{1,180}\.timer",unit): continue
        target=fields[fields.index(unit)+1] if fields.index(unit)+1<len(fields) else ""
        if not re.fullmatch(r"[A-Za-z0-9_.@:-]{1,180}\.(?:service|target|mount|socket)",target): target=""
        units.append({"unit":unit,"activates":target})
        if len(units)>=60: break
    return units

def collect_startup(autostart_entries=None):
    system=_run(["systemctl","list-units","--failed","--no-legend","--no-pager","--plain"])
    user=_run(["systemctl","--user","list-units","--failed","--no-legend","--no-pager","--plain"])
    timers=_run(["systemctl","list-timers","--all","--no-legend","--no-pager","--plain"])
    user_timers=_run(["systemctl","--user","list-timers","--all","--no-legend","--no-pager","--plain"])
    timing=_run(["systemd-analyze","time"],5) if shutil.which("systemd-analyze") else {"returncode":None,"stdout":""}
    blame=_run(["systemd-analyze","blame","--no-pager"],20) if timing["returncode"]==0 else {"returncode":None,"stdout":""}
    mounts=_run(["findmnt","--verify","--tab-file","/etc/fstab"]) if shutil.which("findmnt") else {"returncode":None}
    if autostart_entries is None: autostart_entries=desktop_autostart_inventory()
    return {"system_failed_units":_failed_units(system),"user_failed_units":_failed_units(user),"system_timers":_timer_units(timers),"user_timers":_timer_units(user_timers),"boot_time_available":timing["returncode"]==0,"boot_time_text":timing["stdout"].strip()[:500] if timing["returncode"]==0 else None,"boot_duration_seconds":_boot_duration(timing["stdout"]) if timing["returncode"]==0 else None,"slow_units":_slow_units(blame["stdout"]) if blame["returncode"]==0 else [],"fstab_check":"passed" if mounts["returncode"]==0 else ("issues" if mounts["returncode"] is not None else "unavailable"),"bootloader":_bootloader_inventory(),"autostart_entries":[x for x in (autostart_entries or []) if isinstance(x,dict)][:80]}

def diagnose_startup(r):
    r=r if isinstance(r,dict) else {}
    system=r.get("system_failed_units"); user=r.get("user_failed_units")
    system=system if isinstance(system,list) else []; user=user if isinstance(user,list) else []
    if system: return {"cause":"failed_system_units","title":"System services or mount units failed","detail":"systemd reports: "+", ".join(system[:8]),"next_step":"Inspect each named unit and its dependencies before changing it. Do not blindly reset services."}
    if user: return {"cause":"failed_user_units","title":"User-session services failed","detail":"The current session reports: "+", ".join(user[:8]),"next_step":"Review the named user services and application requirements before changing autostart."}
    if r.get("fstab_check")=="issues": return {"cause":"fstab_validation_issues","title":"Filesystem mount configuration reported validation issues","detail":"findmnt reported a problem while checking /etc/fstab. File contents are not displayed.","next_step":"Check filesystem UUIDs and mount points carefully. Preserve a recovery path before editing."}
    duration=r.get("boot_duration_seconds")
    if isinstance(duration,(int,float)) and duration>60: return {"cause":"slow_boot","title":"Measured system startup exceeded 60 seconds","detail":"systemd-analyze reports {:.1f} seconds. Slow-unit timings are clues, not proof of cause.".format(duration),"next_step":"Review slow units and the boot critical chain before changing startup services."}
    boot=r.get("bootloader",{})
    if isinstance(boot,dict) and boot.get("query_available") and not (boot.get("grub_config_present") or boot.get("systemd_boot_installed")): return {"cause":"bootloader_inventory_inconclusive","title":"Common bootloader assets were not identified","detail":"GRUB configuration and installed systemd-boot were not confirmed. Other layouts are not covered.","next_step":"Identify the installed bootloader before attempting recovery."}
    return {"cause":"startup_healthy_or_inconclusive","title":"No common startup failure was detected","detail":"No failed system/user units, mount validation issues or measured boot delay over 60 seconds were reported. This is not a bootloader integrity check.","next_step":"For an application that fails at login, review its autostart entry and application logs."}

def format_startup(r):
    r=r if isinstance(r,dict) else {}
    lines=["PAKSA OS — BOOT AND STARTUP DIAGNOSTICS","","SYSTEM BOOT"]
    if r.get("boot_time_available"):
        lines.append(str(r.get("boot_time_text") or "Boot timing available"))
        d=r.get("boot_duration_seconds")
        if isinstance(d,(int,float)): lines.append("  Total measured startup: {:.1f} seconds".format(d))
    else: lines.append("  systemd-analyze timing unavailable.")
    for title,key in (("FAILED SYSTEM UNITS","system_failed_units"),("FAILED USER-SESSION UNITS","user_failed_units")):
        lines += ["",title]; value=r.get(key)
        if value is None: lines.append("  Status unavailable.")
        elif value: lines.extend("  "+str(x) for x in value[:20])
        else: lines.append("  None reported.")
    for title,key in (("SCHEDULED SYSTEM TIMERS","system_timers"),("SCHEDULED USER TIMERS","user_timers")):
        lines += ["",title]
        timers=r.get(key)
        if timers is None: lines.append("  Status unavailable.")
        elif timers:
            for timer in timers[:20]:
                if not isinstance(timer,dict): continue
                unit=str(timer.get("unit",""))[:180]
                target=str(timer.get("activates",""))[:180]
                lines.append("  "+unit+(" → "+target if target else ""))
        else: lines.append("  No timers reported.")
    lines += ["","SLOW STARTUP UNITS"]
    slow=r.get("slow_units",[])
    if slow: lines.extend("  {}  {}".format(x.get("duration",""),x.get("unit","")) for x in slow[:8] if isinstance(x,dict))
    else: lines.append("  Timing breakdown unavailable.")
    lines += ["","FILESYSTEM MOUNT CONFIGURATION","  "+str(r.get("fstab_check","unavailable")),"","BOOTLOADER INVENTORY"]
    boot=r.get("bootloader",{})
    if isinstance(boot,dict): lines += ["  GRUB configuration: "+("present" if boot.get("grub_config_present") else "not identified"),"  systemd-boot: "+("installed" if boot.get("systemd_boot_installed") else "not identified"),"  Inventory only; not a bootloader integrity verification."]
    entries=r.get("autostart_entries",[])
    enabled=sum(1 for x in entries if isinstance(x,dict) and x.get("enabled",True))
    lines += ["","DESKTOP AUTOSTART","  {} enabled · {} disabled entries inventoried.".format(enabled,max(0,len(entries)-enabled))]
    for x in entries[:20]:
        if not isinstance(x,dict): continue
        state="enabled" if x.get("enabled",True) else "disabled"
        note=" · TryExec target missing" if x.get("try_exec_missing") else ""
        lines.append("  {} ({}) · {}{}".format(x.get("name","Unnamed"),x.get("scope","Unknown"),state,note))
    d=diagnose_startup(r)
    lines += ["","LIKELY FINDING","  "+d["title"],"  "+d["detail"],"  Recommended next step: "+d["next_step"],"","SAFETY","  Read-only checks. Paksa does not restart/disable services, edit /etc/fstab or modify GRUB/EFI entries.","  Timing and bootloader inventory are partial indicators, not proof of hardware or bootloader integrity.","  Raw journal messages, environment variables, command lines and filesystem configuration contents are not displayed or sent to cloud AI."]
    return "\n".join(lines)