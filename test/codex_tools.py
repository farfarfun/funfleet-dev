"""Loopback Responses fixture for installed Codex versions with deferred MCP tools."""

import json


def peer_call(request, tool, arguments):
    found = [i for i in request["input"] if i.get("type") == "tool_search_output"]
    catalog = request["tools"] + [t for i in found for t in i["tools"]]
    for entry in catalog:
        for function in entry.get("tools", [entry]):
            name = function.get("name", "")
            if name.endswith(tool):
                item = dict(type="function_call", id="fc_peer", call_id="call_peer",
                            name=name, arguments=json.dumps(arguments), status="completed")
                if entry.get("type") == "namespace":
                    item["namespace"] = entry["name"]
                return item
    if not found and any(t["type"] == "tool_search" for t in catalog):
        return dict(type="tool_search_call", id="ts_peer", call_id="find_peer",
                    execution="client", arguments=dict(query=tool), status="completed")
    raise AssertionError("Codex did not advertise " + tool)
