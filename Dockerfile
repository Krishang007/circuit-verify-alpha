FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends ngspice ghdl-llvm verilator build-essential && rm -rf /var/lib/apt/lists/*
WORKDIR /work
COPY pyproject.toml ./
COPY cv cv
COPY src src
RUN pip install --no-cache-dir '.[agent,test]' && useradd -m engineer
COPY examples examples
COPY tests tests
COPY verify.yaml .
RUN mkdir runs && chown engineer runs
USER engineer
ENTRYPOINT ["circuit-verify"]
CMD ["run"]
