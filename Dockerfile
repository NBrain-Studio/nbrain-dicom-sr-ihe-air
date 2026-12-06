FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir .
LABEL org.opencontainers.image.source="https://github.com/NBrain-Studio/nbrain-dicom-sr-ihe-air"
LABEL org.opencontainers.image.description="DICOM PS3.16 TID 1500 Structured Reporting, IHE AI Results (AIR) & HL7 FHIR R4 translator MCP"
LABEL org.opencontainers.image.licenses="MIT"
LABEL io.modelcontextprotocol.server.name="io.github.NBrain-Studio/nbrain-dicom-sr-ihe-air"
ENTRYPOINT ["nbrain-dicom-sr-mcp"]
