# LibreOffice alone, for preview_deck.sh: pandoc_all stays without it.
FROM ubuntu:26.04
RUN apt-get update -y && \
    apt-get install -y -o Acquire::Retries=20 --no-install-recommends \
    libreoffice-impress \
    poppler-utils \
    fonts-roboto && \
    apt-get clean
