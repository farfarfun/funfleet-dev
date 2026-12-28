#!/usr/bin/python3
"""Minimal ACP peer for the isolated Actions runner."""
import json
import sys

if sys.argv[1] == "--version":
    sys.exit()
assert sys.argv[1:] == ["acp"]


def send(**fields):
    print(json.dumps(dict(jsonrpc="2.0", **fields)), flush=True)


print("Initializing ACP",flush=True)
session = "session-abc"
for line in sys.stdin:
    req = json.loads(line)
    method, params = req["method"], req["params"]
    if method == "initialize":
        result = dict(protocolVersion=1, agentCapabilities=dict(loadSession=True))
    elif method == "session/new":
        result = dict(sessionId=session)
        resumed = False
    elif method == "session/load":
        assert params["sessionId"] == session
        result = {}
        resumed = True
    elif method == "session/prompt":
        assert params["sessionId"] == session
        assert resumed == (params["prompt"][0]["text"] == "follow")
        send(method="session/update",params=dict(sessionId=session,update=dict(
            sessionUpdate="tool_call",toolCallId="7",title="read fixture",status="pending",rawInput={"private":"omit"})))
        send(id=7, method="session/request_permission", params=dict(
            sessionId=session, toolCall=dict(toolCallId="7", title="read fixture"),
            options=[dict(kind="allow_once", optionId="once", name="once")]))
        reply = json.loads(sys.stdin.readline())
        assert reply["id"] == 7
        choice = reply["result"]["outcome"]
        assert choice == (dict(outcome="cancelled") if resumed else dict(outcome="selected", optionId="once"))
        send(method="session/update", params=dict(sessionId=session,
             update=dict(sessionUpdate="agent_message_chunk", content=dict(type="text", text=choice["outcome"]))))
        send(method="session/update",params=dict(sessionId=session,update=dict(
            sessionUpdate="tool_call_update",toolCallId="7",status="failed" if resumed else "completed")))
        result = dict(stopReason="end_turn")
    else:
        raise AssertionError(method)
    send(id=req["id"], result=result)
