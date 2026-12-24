"""User-controlled, local-only searchable knowledge library for Paksa AI."""
import hashlib, json, os, re, stat, time, uuid

MAX_RECORDS=50
MAX_TEXT_PER_RECORD=120000
MAX_TOTAL_TEXT=2000000
MAX_FILE_SIZE=5*1024*1024

def _path(path=None):
    if path: return os.path.abspath(path)
    state_home=os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"),".local","state")
    directory=os.path.join(state_home,"paksa-ai")
    os.makedirs(directory,mode=0o700,exist_ok=True); os.chmod(directory,0o700)
    return os.path.join(directory,"knowledge-library.json")

def _validate(records):
    if not isinstance(records,list) or len(records)>MAX_RECORDS: raise ValueError("The knowledge library may contain at most 50 documents.")
    clean=[]; total=0
    for item in records:
        if not isinstance(item,dict): raise ValueError("The knowledge library contains an invalid record.")
        doc_id,project,name,content,added=(item.get(k) for k in ("id","project","name","text","added_at"))
        digest=item.get("sha256")
        if not isinstance(doc_id,str) or not re.fullmatch(r"[0-9a-f]{32}",doc_id): raise ValueError("A knowledge record has an invalid identifier.")
        if not isinstance(project,str) or not project.strip() or len(project)>80 or any(ord(c)<32 for c in project): raise ValueError("A knowledge record has an invalid project name.")
        if not isinstance(name,str) or not name.strip() or len(name)>180 or any(ord(c)<32 for c in name): raise ValueError("A knowledge record has an invalid document name.")
        if not isinstance(content,str) or not content.strip() or len(content)>MAX_TEXT_PER_RECORD: raise ValueError("A knowledge record has empty or oversized text.")
        if not isinstance(added,str) or len(added)>40: raise ValueError("A knowledge record has an invalid date.")
        if not isinstance(digest,str) or not re.fullmatch(r"[0-9a-f]{64}",digest) or hashlib.sha256(content.encode("utf-8")).hexdigest()!=digest: raise ValueError("A knowledge document failed its local content-integrity check.")
        total+=len(content)
        if total>MAX_TOTAL_TEXT: raise ValueError("The knowledge library exceeds its 2,000,000-character storage limit.")
        clean.append({"id":doc_id,"project":project.strip(),"name":name.strip(),"text":content,"added_at":added,"sha256":digest})
    return clean

def make_record(project,name,content):
    content=content if isinstance(content,str) else ""
    record={"id":uuid.uuid4().hex,"project":str(project).strip(),"name":os.path.basename(str(name)).strip(),
            "text":content,"added_at":time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "sha256":hashlib.sha256(content.encode("utf-8")).hexdigest()}
    _validate([record]); return record

def load_library(path=None):
    target=_path(path)
    try: descriptor=os.open(target,os.O_RDONLY|getattr(os,"O_CLOEXEC",0)|getattr(os,"O_NOFOLLOW",0))
    except FileNotFoundError: return []
    try:
        info=os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077: raise ValueError("The knowledge library file has unsafe ownership or permissions.")
        if info.st_size>MAX_FILE_SIZE: raise ValueError("The knowledge library file exceeds its size limit.")
        with os.fdopen(descriptor,"r",encoding="utf-8") as source: descriptor=-1; payload=json.load(source)
    finally:
        if descriptor>=0: os.close(descriptor)
    if not isinstance(payload,dict) or payload.get("format")!="paksa-ai-knowledge" or payload.get("version")!=1: raise ValueError("The knowledge library has an unsupported format.")
    return _validate(payload.get("documents"))

def save_library(records,path=None):
    records=_validate(records); target=_path(path); directory=os.path.dirname(target)
    os.makedirs(directory,mode=0o700,exist_ok=True); os.chmod(directory,0o700)
    temporary=target+"."+uuid.uuid4().hex+".tmp"
    descriptor=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_CLOEXEC",0),0o600)
    try:
        with os.fdopen(descriptor,"w",encoding="utf-8") as output:
            json.dump({"format":"paksa-ai-knowledge","version":1,"documents":records},output,ensure_ascii=False,indent=2)
            output.write("\n"); output.flush(); os.fsync(output.fileno())
        if os.path.getsize(temporary)>MAX_FILE_SIZE: raise ValueError("The knowledge library file exceeds its 5 MB storage limit.")
        os.replace(temporary,target); os.chmod(target,0o600)
    finally:
        try:
            if os.path.exists(temporary): os.unlink(temporary)
        except OSError: pass
    return records

def search_library(records,query,project=None,limit=30):
    if not isinstance(query,str) or not 1<=len(query.strip())<=100: raise ValueError("Enter a search phrase between 1 and 100 characters.")
    if type(limit) is not int or not 1<=limit<=100: raise ValueError("The search result limit is invalid.")
    needle=query.casefold().strip(); results=[]
    for item in _validate(records):
        if project and item["project"]!=project: continue
        text=item["text"]; position=text.casefold().find(needle)
        if needle not in item["name"].casefold() and position<0: continue
        snippet=(text[max(0,position-90):min(len(text),position+len(needle)+180)] if position>=0 else text[:220]).replace("\n"," ").strip()
        results.append({"id":item["id"],"project":item["project"],"name":item["name"],"snippet":snippet})
        if len(results)>=limit: break
    return results

def build_selected_context(records,selected_ids,max_chars=50000):
    if not isinstance(selected_ids,(list,tuple,set)): return ""
    wanted={value for value in selected_ids if isinstance(value,str)}; parts=[]; total=0
    for item in _validate(records):
        if item["id"] not in wanted: continue
        block=f"PROJECT: {item['project']}\nDOCUMENT: {item['name']}\n{item['text']}\n"
        if total+len(block)>max_chars:
            remaining=max_chars-total
            marker="\\n[Context truncated by Paksa AI.]"
            if remaining>len(marker): parts.append(block[:remaining-len(marker)]+marker)
            break
        parts.append(block); total+=len(block)
    return "\n---\n".join(parts)
