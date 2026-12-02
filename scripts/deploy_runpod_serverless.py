#!/usr/bin/env python3
"""Automated Runpod serverless deployer for JimVids."""
import json, sys, httpx

GQL = "https://api.runpod.io/graphql"
HF_TOKEN = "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"

def run_gql(api_key: str, query: str, variables=None) -> dict:
    r = httpx.post(f"{GQL}?api_key={api_key}", json={"query": query, "variables": variables or {}}, timeout=60)
    d = r.json()
    if d.get("errors"):
        raise RuntimeError(json.dumps(d["errors"], indent=2))
    return d.get("data", {})

def create_template(api_key: str) -> str:
    q = """mutation SaveTemplate($in: TemplateInput!) {
        saveTemplate(input: $in) { id name }
    }"""
    inp = {
        "name": "jimvids-ltx25-serverless",
        "imageName": "notrius/ltx-2.5-serverless:cu130",
        "isServerless": True,
        "volumeInGb": 0,
        "containerDiskInGb": 10,
        "env": [
            {"key": "RUN_MODE", "value": "worker"},
            {"key": "PERSIST_WORKSPACE", "value": "true"},
            {"key": "LTX25_PRELOAD_VARIANT", "value": "distilled-int8"},
            {"key": "LTX25_PRELOAD_PROMPT_ENHANCER", "value": "true"},
            {"key": "HUGGINGFACE_ACCESS_TOKEN", "value": HF_TOKEN},
        ],
    }
    data = run_gql(api_key, q, {"in": inp})
    return data["saveTemplate"]["id"]

def create_endpoint(api_key: str, template_id: str) -> str:
    q = """mutation SaveEndpoint($in: EndpointInput!) {
        saveEndpoint(input: $in) { id name gpuIds workersMax }
    }"""
    inp = {
        "name": "jimvids-ltx25",
        "templateId": template_id,
        "gpuIds": "AMPERE_48",
        "idleTimeout": 5,
        "scalerType": "QUEUE_DELAY",
        "scalerValue": 4,
        "workersMin": 0,
        "workersMax": 3,
        "flashBootType": "FLASHBOOT",
    }
    data = run_gql(api_key, q, {"in": inp})
    return data["saveEndpoint"]["id"]

if __name__ == "__main__":
    key = sys.argv[1].strip()
    print("1/2 creating serverless template...")
    tid = create_template(key)
    print("    template:", tid)
    print("2/2 creating serverless endpoint...")
    eid = create_endpoint(key, tid)
    print("    ENDPOINT ID:", eid)
    print(json.dumps({"template_id": tid, "endpoint_id": eid}))
