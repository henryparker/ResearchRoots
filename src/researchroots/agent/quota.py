"""Conservative account-evidence gate; never creates billing or extra accounts."""
import asyncio
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import threading
import time
from ..config import ROOT


LEDGER_LOCK=threading.Lock()  # one app process; portable (no fcntl, works on Windows)


class QuotaBlocked(RuntimeError):pass


class GeminiQuota:
    def __init__(self,model):
        self.model=model
        self.config=Path(os.getenv("RESEARCHROOTS_GEMINI_QUOTA_FILE",ROOT/"config/gemini_quota.json"))
        self.ledger=Path(os.getenv("RESEARCHROOTS_STATE_DIR",ROOT/"state"))/"gemini_requests.json"

    def status(self):
        if not self.config.exists():raise QuotaBlocked("account-specific free-tier/quota evidence is missing; see config/gemini_quota.example.json")
        d=json.loads(self.config.read_text())
        if d.get("model")!=self.model or d.get("free_only_confirmed") is not True:
            raise QuotaBlocked("model/free-only confirmation does not match")
        try:checked=datetime.fromisoformat(d["checked_at"])
        except (KeyError,ValueError):raise QuotaBlocked("invalid quota verification timestamp") from None
        if checked.tzinfo is None or not 0<=(datetime.now(timezone.utc)-checked).total_seconds()<86400:
            raise QuotaBlocked("quota evidence must be timezone-aware and checked within 24 hours")
        for k in ("rpm","tpm","remaining_requests","reserve_requests"):
            if not isinstance(d.get(k),int) or isinstance(d.get(k),bool) or d[k]<0:raise QuotaBlocked("invalid quota field: "+k)
        if not d["rpm"] or not d["tpm"]:raise QuotaBlocked("zero model quota")
        return d

    async def reserve(self,body):
        # Ledger counts every attempted HTTP request, including retry attempts.
        # UTF-8 bytes+512 is conservative planning, not a measured token count.
        estimated=len(json.dumps(body,ensure_ascii=False).encode())+512
        for _ in range(121):
            d=self.status()
            if estimated>d["tpm"]:raise QuotaBlocked("request exceeds conservative TPM planning bound")
            self.ledger.parent.mkdir(parents=True,exist_ok=True)
            with LEDGER_LOCK:
                ledger=json.loads(self.ledger.read_text()) if self.ledger.exists() else {"verification":d["checked_at"],"requests":[]}
                if ledger["verification"]!=d["checked_at"]:ledger={"verification":d["checked_at"],"requests":[]}
                records=ledger["requests"]
                if len(records)>=d["remaining_requests"]-d["reserve_requests"]:
                    raise QuotaBlocked("demo/rehearsal reserve reached; no API request made")
                now=time.time();recent=[r for r in records if now-r["time"]<61]
                wait=bool(len(recent)>=d["rpm"] or sum(r["estimated_input_bound"] for r in recent)+estimated>d["tpm"])
                if not wait:
                    records.append({"time":now,"model":self.model,"estimated_input_bound":estimated})
                    tmp=self.ledger.with_suffix(".tmp");tmp.write_text(json.dumps(ledger,indent=2));tmp.replace(self.ledger)
                    return
            await asyncio.sleep(1)
        raise QuotaBlocked("rate-limit wait budget exhausted")
