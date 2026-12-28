from turnaround.archive import archive
from turnaround.model import Event


def test_event_log_is_written_to_s3_as_json_lines():
    calls = []

    class S3:
        def put_object(self, **kwargs):
            calls.append(kwargs)

    url = archive([Event("a", "TO1", "fueling", "started", 1)], "bucket", "logs/x.jsonl", S3())
    assert url == "s3://bucket/logs/x.jsonl"
    assert b'"flight": "TO1"' in calls[0]["Body"]
