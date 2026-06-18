FROM public.ecr.aws/lambda/python:3.12

WORKDIR /app

# Install system dependencies and Python packages
# Note: Amazon Linux 2023 uses microdnf instead of yum
RUN microdnf update -y && microdnf install -y \
    gcc \
    gcc-c++ \
    mesa-libGL \
    && microdnf clean all \
    && pip install "raganything==1.2.8" \
    && mkdir -p /app/sample-files /app/output /app/rag_storage /app/logs

# Copy the main application file
COPY ragx_parser_example_main.py ./main.py

# Copy .env file if it exists (optional)
COPY .env* ./

# Create directories for input/output
RUN mkdir -p /app/sample-files /app/output /app/rag_storage

# Set environment variables with defaults
ENV PARSER=mineru
ENV TARGET_LANG=korean
ENV LOG_DIR=/app/logs
ENV VERBOSE=true
ENV ENABLE_GRAPH_ANALYSIS=Y

# Create log directory
RUN mkdir -p /app/logs

# Set the entrypoint to run the Python script
ENTRYPOINT ["python", "main.py"]

# Default command (can be overridden)
CMD ["--help"]

