"""Defensive static review of user-selected scripts; never executes or modifies input."""
import hashlib, os, re, shutil, stat, subprocess

MAX_SCRIPT_BYTES=1024*1024
SCRIPT_EXTENSIONS={".py",".sh",".bash",".zsh",".js",".mjs",".cjs",".ps1",".bat",".cmd",".vbs",".rb",".pl",".php"}
RULES=(
 ("critical","Downloads a program and runs it at once, unseen",re.compile(r"(?i)(?:\b(?:curl|wget)\b[^|]*\|\s*(?:sudo\s+)?(?:(?:ba|da|z|k)?sh|python3?|perl)\b|(?:ba)?sh\s+(?:-c\s+[\"']?\$\(|<\()\s*(?:curl|wget)\b|\biex\b.{0,40}\b(?:downloadstring|irm|iwr)\b|\b(?:irm|iwr)\b[^|]*\|\s*iex\b)")),
 ("critical","Gives someone else control over the network",re.compile(r"(?i)(?:/dev/(?:tcp|udp)/|\b(?:nc|ncat)\b.{0,60}\s-[a-z]*[ec]\b|\bsocat\b.{0,80}\bexec:)")),
 ("critical","Security control tampering",re.compile(r"(?i)\b(?:ufw\s+disable|systemctl\s+(?:stop|disable)\s+(?:apparmor|clamav|ufw)|setenforce\s+0|iptables\s+-F)\b")),
 ("high","Credential or secret access",re.compile(r"(?i)(?:/etc/shadow|\.ssh/id_(?:rsa|ed25519)|\.aws/credentials|login data|keyring\.get_password|credential files?)")),
 ("high","Persistence modification",re.compile(r"(?i)(?:/etc/systemd/system|/etc/cron|crontab\s|autostart|startup folder|\\currentversion\\run)")),
 ("high","Dynamic execution or shell invocation",re.compile(r"(?i)(?:\bos\.system\s*\(|\bos\.popen\s*\(|\bsubprocess\.(?:run|popen|call|check_output)\s*\(|\bshell\s*=\s*true|\beval\s*\(|\bexec\s*\(|(?:bash|sh|powershell)\s+-c\b)")),
 ("high","Obfuscation or encoded execution",re.compile(r"(?i)(?:base64\.b64decode|marshal\.loads|powershell.{0,30}-(?:enc|encodedcommand)|fromhex\s*\()")),
 ("high","Destructive file or disk operations",re.compile(r"(?i)(?:shutil\.rmtree|os\.(?:remove|unlink)\s*\(|rm\s+-rf\b|diskpart\b|format\s+[a-z]:)")),
 ("medium","Outbound network transfer",re.compile(r"(?i)(?:requests\.(?:post|put)\s*\(|urllib\.request\.urlopen|socket\.connect\s*\(|\b(?:curl|wget|scp|sftp)\s)")),
 ("medium","Privilege or account changes",re.compile(r"(?i)(?:\bsudo\s|\bpkexec\s|\bsetuid\s*\(|\buseradd\s|\bnet\s+user\b)")),
)

def _read_script(path,home=None):
    home=os.path.realpath(home or os.path.expanduser("~")); resolved=os.path.abspath(os.path.expanduser(path))
    try:
        if os.path.commonpath([home,resolved])!=home: raise ValueError("For safety, script review is limited to your home folder.")
    except ValueError: raise ValueError("For safety, script review is limited to your home folder.")
    if os.path.splitext(resolved)[1].casefold() not in SCRIPT_EXTENSIONS: raise ValueError("Choose a supported script file (.py, .sh, .js, .ps1 and related formats).")
    descriptor=os.open(resolved,os.O_RDONLY|getattr(os,"O_CLOEXEC",0)|getattr(os,"O_NOFOLLOW",0))
    try:
        info=os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid(): raise ValueError("Choose a regular script file owned by your user account.")
        if info.st_size>MAX_SCRIPT_BYTES: raise ValueError("Script review is limited to files of 1 MB.")
        chunks=[]; total=0
        while True:
            chunk=os.read(descriptor,min(65536,MAX_SCRIPT_BYTES+1-total))
            if not chunk: break
            chunks.append(chunk); total+=len(chunk)
            if total>MAX_SCRIPT_BYTES: raise ValueError("Script changed or exceeded the 1 MB review limit.")
        raw=b"".join(chunks)
    finally: os.close(descriptor)
    if b"\x00" in raw: raise ValueError("The selected file appears to be binary, not a readable script.")
    return resolved,raw,info

def analyze_script(text):
    if not isinstance(text,str): raise ValueError("Script content must be text.")
    if len(text.encode("utf-8"))>MAX_SCRIPT_BYTES: raise ValueError("Script review is limited to files of 1 MB.")
    findings=[]
    for number,line in enumerate(text.splitlines(),1):
        for severity,title,pattern in RULES:
            match=pattern.search(line)
            if match:
                findings.append({"severity":severity,"title":title,"line":number,"indicator":match.group(0)[:100]})
                if len(findings)>=80: break
        if len(findings)>=80: break
    rank={"low":0,"medium":1,"high":2,"critical":3}
    risk=max((item["severity"] for item in findings),key=lambda value:rank[value],default="low")
    return {"risk":risk,"findings":findings,"truncated":len(findings)>=80}

def _clamav_scan(path):
    executable=shutil.which("clamscan")
    if not executable: return {"status":"unavailable","detail":"ClamAV command-line scanner is not installed."}
    try:
        result=subprocess.run([executable,"--no-summary","--infected","--follow-dir-symlinks=0","--follow-file-symlinks=0","--",path],
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=300,check=False)   # reading its lists takes an old computer a minute
    except subprocess.TimeoutExpired: return {"status":"error","detail":"ClamAV scan timed out after 5 minutes."}
    except OSError as exc: return {"status":"error","detail":str(exc)[:300]}
    detail=(result.stdout or result.stderr or "ClamAV returned no detail.").strip()[:1000]
    if "No supported database files" in detail: return {"status":"unavailable","detail":"The virus lists are not downloaded yet. That happens by itself once this computer is on the internet."}
    if result.returncode==0: return {"status":"clean","detail":detail}
    if result.returncode==1: return {"status":"infected","detail":detail}
    return {"status":"error","detail":detail}

def review_script_file(path,home=None,run_antivirus=True):
    resolved,raw,_=_read_script(path,home)
    analysis=analyze_script(raw.decode("utf-8-sig",errors="replace"))
    antivirus=_clamav_scan(resolved) if run_antivirus else {"status":"skipped","detail":"Antivirus scanning was not requested."}
    if antivirus["status"]=="infected": analysis["risk"]="critical"
    return {"name":os.path.basename(resolved),"path":resolved,"size":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "risk":analysis["risk"],"findings":analysis["findings"],"truncated":analysis["truncated"],"antivirus":antivirus}

def format_script_report(report):
    if not isinstance(report,dict): raise ValueError("Invalid script review report.")
    antivirus=report.get("antivirus",{})
    lines=["# Paksa AI — Script security review","","File: "+str(report.get("name","unknown")),
        "SHA-256: "+str(report.get("sha256","unavailable")),"Size: "+str(report.get("size",0))+" bytes",
        "Heuristic risk: "+str(report.get("risk","unknown")).upper(),
        "ClamAV: "+str(antivirus.get("status","unknown")).upper(),str(antivirus.get("detail","")),"","## Findings"]
    findings=report.get("findings",[])
    if findings:
        for item in findings: lines.append(f"- **{item['severity'].upper()} — {item['title']}** (line {item['line']}): {item['indicator']}")
    else: lines.append("No listed high-risk patterns were identified by the local heuristic rules.")
    if report.get("truncated"): lines.append("[Finding list capped at 80 indicators.]")
    lines.extend(["","## Safe next steps",
        "Do not run a script with unexplained high-risk indicators. Verify its source, review the relevant lines, and compare its behavior with the task it claims to perform.",
        "If the file may already have run, review Paksa Guard alerts and the Paksa OS Center → Attacks page. Use existing user-approved Guard controls for any process decision; this report does not stop or quarantine anything.",
        "A clean antivirus result or absence of heuristic findings does not prove a script is safe. Benign administration tools can trigger these rules, and new or obfuscated threats can evade them.",
        "The selected file was inspected as data only. Paksa AI did not execute, modify, upload or quarantine it."])
    return "\n".join(lines)+"\n"
