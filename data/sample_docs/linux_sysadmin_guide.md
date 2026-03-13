# Linux System Administration Runbook

## Disk Space Management

### Symptoms
- "No space left on device" errors
- Applications failing to write data
- Log rotation failures

### Emergency Procedure
```bash
# 1. Check disk usage
df -h

# 2. Find largest directories
du -sh /* 2>/dev/null | sort -rh | head -10

# 3. Find large files
find / -xdev -size +100M -exec ls -lh {} \;

# 4. Check for deleted but open files
lsof +L1 | grep deleted

# 5. Clear systemd journal
journalctl --vacuum-size=500M

# 6. Clean package cache
apt-get clean  # Debian/Ubuntu
yum clean all  # RHEL/CentOS
```

### Prevention
- Configure logrotate for all services
- Monitor disk at 80% and 90% thresholds
- Use separate partitions for /var/log and /tmp
- Set up automated cleanup cron jobs

---

## Memory Management

### Symptoms
- High swap usage
- OOM killer activating
- System sluggishness

### Diagnostic Commands
```bash
free -h
vmstat 1 5
top -bn1 -o %MEM | head -20
cat /proc/meminfo
slabtop -s c | head -20
```

### Common Fixes
- Identify memory-hungry processes and restart them
- Tune swappiness: `sysctl vm.swappiness=10`
- Set resource limits via systemd or cgroups
- Add swap space as a temporary measure

---

## Network Troubleshooting

### Connection Refused
```bash
# Check if service is listening
ss -tlnp | grep <port>
netstat -tlnp | grep <port>

# Check firewall
iptables -L -n
firewall-cmd --list-all

# Test connectivity
curl -v telnet://<host>:<port>
nc -zv <host> <port>
```

### DNS Issues
```bash
nslookup <hostname>
dig <hostname>
cat /etc/resolv.conf
systemd-resolve --status
```

---

## Service Management

### Systemd Commands
```bash
# Check service status
systemctl status <service>

# View recent logs
journalctl -u <service> -n 50 --no-pager

# Restart service
systemctl restart <service>

# Check failed services
systemctl list-units --failed
```
