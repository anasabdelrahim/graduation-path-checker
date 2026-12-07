# Gunicorn reads this file automatically when it starts in this folder.
# The plan page waits for the AI (up to about 30 s), which is as long as gunicorn's
# default limit, so the server killed the request ("WORKER TIMEOUT").
timeout = 90
