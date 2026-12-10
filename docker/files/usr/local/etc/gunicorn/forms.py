# Gunicorn-django settings
bind = ["0.0.0.0:8000"]
name = "forms"
python_path = "/app"

# Run
graceful_timeout = 90
timeout = 90
workers = 3

# Logging
# Using '-' for the access log file makes gunicorn log accesses to stdout
accesslog = "-"
# Using '-' for the error log file makes gunicorn log errors to stderr
errorlog = "-"
loglevel = "info"

# The container user has no writable home: do not open the control socket
# (gunicorn 25 defaults to ~/.gunicorn).
control_socket_disable = True
