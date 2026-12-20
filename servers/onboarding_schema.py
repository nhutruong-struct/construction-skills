"""Shared onboarding tool schemas used by the static catalog and runtime."""
from servers import coach


def obj(**fields):
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


def string(limit=128):
    return {"type": "string", "minLength": 1, "maxLength": limit}


def pick(*values):
    return {"type": "string", "enum": list(values)}


def tool(name, description, inputs, outputs):
    return dict(name=name, description=description, inputSchema=inputs, outputSchema=outputs)


def onboarding():
    text = string(12000)
    strings = {"type": "array", "items": string()}
    result = obj(status=pick("matched", "unknown", "ambiguous"), step=pick("clarify", *coach.FLOW),
                 role_id={"anyOf": [string(), {"type": "null"}]}, role={"type": "string"},
                 message={"type": "string"}, candidates=strings, product={"type": "string"},
                 question=text, guide=text, tools=strings, skills=strings, resource=string(256))
    return [
        tool("onboarding_start", "Use when someone introduces their construction job or is new to a role, "
             "e.g. Tôi là QS, kỹ sư BIM, chỉ huy trưởng. Detect the Vietnamese/English title and select "
             "a skill sequence. Return only the first handover step or a clarifying question to the learner.",
             obj(statement=string(1000)), result),
        tool("onboarding_step", "Coach the next step using the matched role_id. Audit received documents, "
             "practice with mock data, give feedback only after an attempt, draft from real evidence, "
             "verify, hand off or assess readiness. No signature or approval.",
             obj(role_id=string(), step=pick(*coach.FLOW)), result)
    ]
