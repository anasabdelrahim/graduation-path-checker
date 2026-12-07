# Gunicorn reads this file automatically when it starts in this folder.
# The plan page waits for the AI (up to about 30 s), which is as long as gunicorn's
# default limit, so the server killed the request ("WORKER TIMEOUT").
timeout = 90

# One worker with threads: while one student's plan waits for the AI, other
# students are served by other threads instead of waiting in a queue.
# Stress test (AI faked as an 8 s wait): 12 students at once took 96 s for the
# last one with the default worker; with threads every plan was back in about 8 s.
worker_class = "gthread"
threads = 16
