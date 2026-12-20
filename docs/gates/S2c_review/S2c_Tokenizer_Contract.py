"""Run at the repo root with uv run python path/to/S2c_Tokenizer_Contract.py.
Uses the actual tokenizer name producer and a shipped streamed example.
No inference, network access, model weights, run logs or schema edits.
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd()))
from range_service.agents.llama import ServerTokenizer
from range_service import contracts

record=json.loads(Path("contracts/examples/decision_record/valid/streamed_timeout.json").read_text(encoding="utf8"))
def check(name):
    record["context"]["tokenizer"]=name
    errors=contracts.problems("decision_record",record)
    return {"length":len(name),"accepted":not errors,"errors":len(errors),
            "tokenizer_error":any("$.context.tokenizer" in str(p) for p in errors)}

cases={"shipped":check(record["context"]["tokenizer"])}
for label,model_id in (("focal","gemma4_12b_qat@0123456789ab"),
                       ("npc","qwen35_4b_q4km@0123456789ab"),
                       ("no_revision","model"),("long","m"*52)):
    tok=ServerTokenizer(port=0,api_key="",model_id=model_id)
    cases[label]=check(tok.name)
    cases[label+"_separator_control"]=check(tok.name.replace("@",":"))
    tok.fallbacks=1
    cases[label+"_approx"]=check(tok.name)
print(json.dumps(cases,indent=2))
