FROM python:3.11-slim

WORKDIR /app

# Install dependencies first (layer cache)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source
COPY . .

# Install the package in editable mode
RUN pip install --no-cache-dir -e .

# Default: run the test suite
CMD ["pytest", "-v"]
