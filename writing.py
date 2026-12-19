"""Citation reconciliation is local. Only explicit reference PMIDs can leave this process."""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "vendor" / "academic-writing-skills" / "audit_citations.py"
PMID = re.compile(r"(?i)(?:\bPMID\s*:?\s*|https?://pubmed\.ncbi\.nlm\.nih\.gov/)([1-9][0-9]{0,8})\b")
DOI = re.compile(r"(?i)\b10\.[0-9]{4,9}/[^\s<>\"]+")
HEADING = re.compile(r"(?i)^\s*(?:#{1,6}\s*)?(?:references|bibliography|kaynakça)\s*:?\s*$")

def audit(text):
    if not SCRIPT.is_file():
        raise ValueError("Academic Writing Skills audit_citations.py is not installed")
    with tempfile.TemporaryDirectory(prefix="captains-ref-") as d:
        draft = Path(d)/"draft.md"
        draft.write_text(text,encoding="utf-8")
        try:
            proc=subprocess.run([sys.executable,"-I",str(SCRIPT),str(draft),"--json"],
                                cwd=d,timeout=20,capture_output=True,env={"PYTHONUTF8":"1"})
            data=json.loads(proc.stdout)
        except (OSError,subprocess.TimeoutExpired,ValueError) as exc:
            raise ValueError("Local citation audit failed") from exc
        if proc.returncode not in (0,1) or data.get("status")=="ERROR":
            raise ValueError("Could not audit this manuscript")
        data.pop("artifact",None)
        for finding in data.get("findings", []):
            finding.pop("artifact", None)
        return data

def reconcile(client,args):
    text=args.get("markdown")
    online=args.get("lookup",True)
    if not isinstance(text,str) or not text.strip() or len(text)>120000 or type(online) is not bool:
        raise ValueError("Provide 1–120000 characters of Markdown and an optional boolean lookup")
    lines=text.splitlines()
    refs=[]; start=None
    for n,line in enumerate(lines):
        if HEADING.fullmatch(line):
            start=n
            lines[n]="## References"
            break
    if start is not None:
        for n in range(start+1,len(lines)):
            line=lines[n]
            if re.match(r"^\s*#{1,6}\s+",line):
                lines=lines[:n]
                break
            ids=list(dict.fromkeys(PMID.findall(line)))
            dois=list(dict.fromkeys(d.rstrip('.,;').lower() for d in DOI.findall(line)))
            for pid in ids:
                refs.append((n+1,pid,dois,len(ids)>1 or len(dois)>1))
    unique=list(dict.fromkeys(r[1] for r in refs))
    if len(refs)>50:
        raise ValueError("Limit to 50 PMID entries per audit")
    result=audit("\n".join(lines))
    articles=client._fetch_articles(unique) if online and unique else {}
    rows=[]
    for line,pid,dois,ambiguous in refs:
        item=articles.get(pid)
        doi=(item or {}).get("doi")
        check="not_compared"
        if ambiguous:
            check="ambiguous_line"
        elif doi and dois:
            check="match" if doi.lower()==dois[0] else "mismatch"
        rows.append({"line":line,"pmid":pid,"url":f"https://pubmed.ncbi.nlm.nih.gov/{pid}/",
                     "lookup":"offline" if not online else ("found" if item else "not_returned"),
                     "doi_check":check,"reference_dois":dois,"pubmed_doi":doi,
                     "title":(item or {}).get("title"),"abstract_available":bool((item or {}).get("abstract"))})
    return {"citation_audit":result,"records":rows,"claims_verified":False,
            "scope":"Checks in-text references locally. Only explicit PMIDs checked. Compare DOI on same line only. Verify title, population, outcome and timing against original text before relying on claims."}
