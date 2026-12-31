FROM alpine@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e
RUN apk add --no-cache rsyslog=8.2610.0-r1 rsyslog-openssl=8.2610.0-r1 rsyslog-zstd=8.2610.0-r1 libcap-ng=0.9.6-r0 libcrypto3=3.5.10-r0 libestr=0.1.11-r4 libfastjson=1.2304.0-r4 libssl3=3.5.10-r0 libuuid=2.42.4-r3 yaml=0.2.7-r0 zlib=1.4-r0 zstd-libs=1.6.0-r1 && addgroup -g 1000 hhf-rsyslog && adduser -D -H -u 1000 -G hhf-rsyslog -s /sbin/nologin hhf-rsyslog && mkdir -p /var/log/hhf-rsyslog && chown 1000:1000 /var/log/hhf-rsyslog && chmod 0700 /var/log/hhf-rsyslog
RUN install -d -m 0755 /etc/hhf-rsyslog
COPY --chmod=0644 config/rsyslog.conf /etc/hhf-rsyslog/rsyslog.conf
COPY LICENSES/ /usr/share/licenses/hhf-rsyslog/
RUN chmod 0755 /usr/share/licenses/hhf-rsyslog && chmod 0644 /usr/share/licenses/hhf-rsyslog/*
LABEL org.opencontainers.image.title="HHF rsyslog packaging candidate" org.opencontainers.image.version="8.2610.0" org.opencontainers.image.upstream-source="https://github.com/rsyslog/rsyslog" org.opencontainers.image.upstream-revision="4734a93f4a34c4321d55b58f46ca401abe791330"
USER 1000:1000
RUN test -r /etc/hhf-rsyslog/rsyslog.conf && rsyslogd -N1 -f /etc/hhf-rsyslog/rsyslog.conf
EXPOSE 1514/tcp 1514/udp
ENTRYPOINT ["/usr/sbin/rsyslogd"]
CMD ["-n","-iNONE","-f","/etc/hhf-rsyslog/rsyslog.conf"]
