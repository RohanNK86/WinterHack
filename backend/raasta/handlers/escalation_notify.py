"""Step Functions waitForTaskToken task (owner: Rohan; calls Chaithanya's raasta.voice for calls).

Input: {"stage": "ASK_PAPA|DAUGHTER|NEIGHBOUR|GUARD|EVERYONE", "incident_id", "elder_id", "token"}
1. Save token as incident.current_task_token; append stage to incident.timeline.
2. Cedar NotifyFamily as System::"escalation" (skip for ASK_PAPA, which calls Papa himself).
3. ASK_PAPA -> raasta.voice.call_papa(flow="ask-papa"); others -> add responder to `notified`,
   SNS SMS with deep link /rescue?incident=<id>, raasta.voice.call_responder(...).
Return nothing; the run resumes when someone calls SendTaskSuccess, or the stage times out.
"""


def handler(event, context):
    raise NotImplementedError("TODO(rohan)")
