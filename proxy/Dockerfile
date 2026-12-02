FROM nginx:1.27-bookworm
LABEL maintainer="Admin RotaAlt <admin@rotaalt.com>"

RUN DEBIAN_FRONTEND=noninteractive \
    apt-get update -q --fix-missing && \
    apt-get -y install --no-install-recommends \
        ctpl \
        inotify-tools \
        openssh-server

COPY files /
COPY templates /templates
RUN  sed -i 's/\r$//' /entrypoint.sh && \
     chmod +x /entrypoint.sh
RUN  chmod -f 400 /root/.ssh/id_ecdsa || true

ENTRYPOINT [ "/entrypoint.sh" ]
