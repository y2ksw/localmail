# localmail
2025-11-06

Lightweight email server, intended to use in _**private**_ spaces, like home and home office, with no need to send to or receive email from external servers.

## Manual database creation (server script runs this at first startup)
```shell
sqlite3 mail.db < script/mail.sql
```

## Run as a systemd service
Don't run the mail server with _**root**_ privileges.

You will need to create a new system user and group named _**localmail**_ with no login rights, in order to use the provided service.

```shell
# Install service
systemctl enable /opt/localmail/script/localmail.service
systemctl start localmail.service
systemctl status localmail.service

# Update service after changes
systemctl daemon-reload
systemctl restart localmail.service
systemctl status localmail.service

# Uninstall service
systemctl stop localmail.service
systemctl disable localmail.service
```

### Important notes
- The mail server can't receive from or send to external servers.
- If you run the server with an unprivileged user, consider using ports beyond 1024.
- The SMTP server handles special commands for user creation and password changes (see examples below).
- The username could be literally any email address: have your private google.com staff at home :-)
- The hashed password should be created by bcrypt and stored as a byte array, if you create users from a script.
- Missing senders can't be replied to.
- Missing recipients are silently dropped.
- Mail data can contain literally any email content, including attachments; the size limit is given by the server settings and the sqlite engine.
- It was tested with the most recent Thunderbird and iMac Mail clients, and sendemail command line utility. Both mail clients object strongly to the lax security requirements and the mail boxes can be configured with considerable ease when working off-line.
- It was also tested on public servers with ssh tunnelling on localhost.
- NEVER allow public access, although it was tested publicly, too, with a quickly growing hacker and spammer audience, which helped hardening the code :-)

## EXAMPLES
### Create valid new admin user

```
% telnet 127.0.0.1 2525
Trying 127.0.0.1...
Connected to localhost.
Escape character is '^]'.
220 SMTP Service Ready
USERGEN anything_you_want
250 decrease.green@example.com
PASSGEN anything_you_want
250 HGM.djBmWNv)amr(
USERADD anything_you_want admin@example.com HGM.djBmWNv)amr(     
250 OK
AUTH PLAIN AGFkbWluQGV4YW1wbGUuY29tAEhHTS5kakJtV052KWFtcig=
235 Authentication successful
QUIT
221 Bye
Connection closed by foreign host.
```

### Change password

```
% telnet 127.0.0.1 2525
Trying 127.0.0.1...
Connected to localhost.
Escape character is '^]'.
220 SMTP Service Ready
USERPWD anything_you_want admin@example.com abc     
250 OK
AUTH PLAIN AGFkbWluQGV4YW1wbGUuY29tAGFiYw==
235 Authentication successful
QUIT
221 Bye
Connection closed by foreign host.
```

### Get AUTH PLAIN from terminal

Doesn't work correctly, if username or password start with a number.

```terminaloutput
echo AUTH PLAIN $(echo -n "\0admin@example.com\0abc" | base64)
AUTH PLAIN AGFkbWluQGV4YW1wbGUuY29tAGFiYw==
```
