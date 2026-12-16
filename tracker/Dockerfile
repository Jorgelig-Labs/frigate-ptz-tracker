FROM python:3.12-alpine
WORKDIR /app
COPY *.py ./
COPY profiles ./profiles
COPY tests ./tests
RUN python -m py_compile *.py && python -m unittest discover -s tests -q && rm -rf tests __pycache__
ENV PYTHONUNBUFFERED=1 TRACKER_CONFIG=/config/tracker.json DATA_DIR=/data PTZ_PROFILES_DIR=/app/profiles
USER 1000:1000
# ptz_tracker.py is the v3 entry point; petcam_ptz.py stays as an alias for v2 deployments.
ENTRYPOINT ["python", "/app/ptz_tracker.py"]
CMD ["run"]
