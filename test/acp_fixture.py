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
configured = False
model = dict(category="model",id="provider",type="select",currentValue="old",
             options=[dict(group="one",options=[dict(value="fixture/test-v2")])])
effort = dict(category="thought_level",id="reasoning",type="select",currentValue="low",
              options=[dict(group="private", options=[dict(value="low"),dict(value="medium",name="private")]),
                       dict(value="medium"),dict(value="private invalid")])
for line in sys.stdin:
    req = json.loads(line)
    method, params = req["method"], req["params"]
    if method == "initialize":
        assert params["clientCapabilities"]["session"]["tokenUsage"] == {}
        result = dict(protocolVersion=1, agentCapabilities=dict(loadSession=True))
    elif method == "session/new":
        result = dict(sessionId=session,configOptions=[model])
        resumed = False
    elif method == "session/load":
        assert params["sessionId"] == session
        result = dict(modes=dict(currentModeId="build",availableModes=[dict(id="build"),dict(id="plan")]))
        resumed = True
        selected_mode = None
    elif method=="session/set_mode":
        assert resumed and params["sessionId"]==session and params["modeId"] in ("build","plan")
        selected_mode=params["modeId"]
        result={}
    elif method == "session/set_config_option":
        assert params["sessionId"]==session and not resumed
        if params["configId"]=="provider":
            assert params["value"]=="fixture/test-v2"
            model["currentValue"]="fixture/test-v2"
        else:
            assert params["configId"]=="reasoning" and params["value"]=="medium" and model["currentValue"]=="fixture/test-v2"
            effort["currentValue"]="medium"
            configured=True
        result=dict(configOptions=[model,effort])
    elif method=="session/set_model":
        assert resumed and params==dict(sessionId=session,modelId="legacy")
        configured=True
        result={}
    elif method == "session/prompt":
        assert configured
        text=params["prompt"][0]["text"]
        if resumed: assert selected_mode==("build" if text=="back to build" else "plan")
        assert params["sessionId"] == session
        assert resumed == (text in ("follow","back to build"))
        send(method="session/update",params=dict(sessionId=session,update=dict(
            sessionUpdate="tool_call",toolCallId="7",title="read fixture",status="pending",rawInput={"private":"omit"})))
        for kind,key in [("allow_always","once"),("allow_once","other")]:
            send(id=6,method="session/request_permission",params=dict(
                sessionId=session,toolCall=dict(toolCallId="6",title="ambiguous grant"),
                options=[dict(kind="allow_once",optionId="once"),dict(kind=kind,optionId=key)]))
            assert json.loads(sys.stdin.readline())["result"]["outcome"]==dict(outcome="cancelled")
        send(id=7, method="session/request_permission", params=dict(
            sessionId=session, toolCall=dict(toolCallId="7", title="read fixture",kind="read",rawInput=dict(offset=1) if resumed else dict(filePath="file.md")),
            options=[dict(kind="allow_once", optionId="once", name="once")]))
        reply = json.loads(sys.stdin.readline())
        assert reply["id"] == 7
        choice = reply["result"]["outcome"]
        assert choice == (dict(outcome="cancelled") if resumed else dict(outcome="selected", optionId="once"))
        send(method="session/update", params=dict(sessionId=session,
             update=dict(sessionUpdate="agent_message_chunk", content=dict(type="text", text=choice["outcome"]))))
        send(method="session/update",params=dict(sessionId=session,update=dict(
            sessionUpdate="tool_call_update",toolCallId="7",status="failed" if resumed else "completed")))
        send(method="session/update",params=dict(sessionId=session,update=dict(
            sessionUpdate="tool_call_update",toolCallId="7",title="read fixture",rawOutput="private")))
        for cached in (1,2):
            send(method="session/update",params=dict(sessionId=session,update=dict(sessionUpdate="token_usage",
                 usage=dict(inputTokens=5,outputTokens=1,totalTokens=6,cachedReadTokens=cached))))
        send(method="session/update",params=dict(sessionId=session,update=dict(
            sessionUpdate="usage_update",used=800,size=1000,cumulativeUsage=dict(totalTokens=9999))))
        result = dict(stopReason="end_turn", usage=dict(inputTokens=99, outputTokens=1, totalTokens=100))
    else:
        raise AssertionError(method)
    send(id=req["id"], result=result)
