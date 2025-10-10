FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DEBIAN_FRONTEND=noninteractive \
    SAXON_JAR=/opt/saxon/saxon-he.jar

RUN apt-get update && apt-get install -y --no-install-recommends \
    openjdk-17-jre-headless ca-certificates curl unzip \
 && rm -rf /var/lib/apt/lists/*

ARG VERAPDF_VERSION=1.26.0
RUN mkdir -p /opt/verapdf && \
    curl -fsSL -o /opt/verapdf/verapdf.zip https://github.com/veraPDF/veraPDF-apps/releases/download/v${VERAPDF_VERSION}/verapdf-cli-${VERAPDF_VERSION}-linux.zip && \
    unzip -q /opt/verapdf/verapdf.zip -d /opt/verapdf && \
    ln -s /opt/verapdf/verapdf-cli-${VERAPDF_VERSION}/verapdf /usr/local/bin/verapdf

ARG SAXON_VERSION=12.4
RUN mkdir -p /opt/saxon && \
    curl -fsSL -o ${SAXON_JAR} https://repo1.maven.org/maven2/net/sf/saxon/Saxon-HE/${SAXON_VERSION}/Saxon-HE-${SAXON_VERSION}.jar

WORKDIR /app
COPY pyproject.toml ./
COPY fx_cli ./fx_cli
RUN pip install --upgrade pip && pip install .

RUN mkdir -p /app/pdf /app/xml /app/deliver /app/reports
ENTRYPOINT ["fx-cli"]
