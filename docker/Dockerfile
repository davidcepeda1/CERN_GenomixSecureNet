# Test SFTP endpoint: key-only auth, single unprivileged user.
FROM alpine:3.20
RUN apk add --no-cache openssh-server \
 && adduser -D genomix \
 && echo 'genomix:*' | chpasswd -e \
 && install -d -o genomix -g genomix /home/genomix/upload
COPY sshd_config /etc/ssh/sshd_config
COPY entrypoint.sh /entrypoint.sh
EXPOSE 22
ENTRYPOINT ["/bin/sh", "/entrypoint.sh"]
