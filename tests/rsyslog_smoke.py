#!/usr/bin/env python3
"""Private synthetic Syslog TCP/UDP, fixed JSON path, rotation/restart."""
import json
import secrets
import subprocess
import sys
import time

PYTHON = "python@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a"
SEND = r'''
import socket,sys
mode,kind,marker=sys.argv[1:]
if kind=="valid":
 wire=("<14>1 2026-01-01T00:00:00Z synthetic.invalid hhf-smoke 123 ID47 - "+marker).encode()
elif kind=="malformed":
 wire=b'<999>bad ../not-a-path "'+marker.encode()+b'"\x01\x00\n{"fake":"record"}'
elif kind=="oversize":
 wire=b'<14>1 2026-01-01T00:00:00Z synthetic.invalid hhf-smoke 123 ID47 - '+marker.encode()+b'X'*10240
else: raise AssertionError("unknown fixture")
if mode=="udp":
 with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:s.sendto(wire,("127.0.0.1",1514))
else:
 with socket.create_connection(("127.0.0.1",1514),timeout=3) as s:
  s.sendall(str(len(wire)).encode()+b" "+wire)
  s.shutdown(socket.SHUT_WR)
'''
def require(x,msg):
    if not x: raise RuntimeError(msg)
def d(*args,ok=True,timeout=120):
    p=subprocess.run(["docker",*args],capture_output=True,text=True,timeout=timeout)
    if ok and p.returncode:raise RuntimeError(f"Docker {args[0]} failed ({p.returncode}): {p.stderr[-1500:]}")
    return p
def send(c,mode,kind,mark,ok=True):
    return d("run","--rm","--network",f"container:{c}","--read-only","--cap-drop","ALL",
             "--security-opt","no-new-privileges","--user","1000:1000","--entrypoint","python",
             PYTHON,"-c",SEND,mode,kind,mark,ok=ok)
def read(c,name="messages.jsonl",ok=False):
    r=d("exec",c,"cat","/var/log/hhf-rsyslog/"+name,ok=ok)
    if r.returncode:return []
    # Validate every physical JSONL line, not merely extract substring from raw data.
    lines=[line for line in r.stdout.splitlines() if line]
    rows=[json.loads(line) for line in lines]
    require(all(set(row)=={"hostname","program","message"} and all(isinstance(v,str) for v in row.values()) for row in rows),"unexpected JSON log record schema")
    return rows
def wait_mark(c,marker):
    for _ in range(20):
        rows=read(c)
        if any(marker in r["message"] for r in rows):return rows
        time.sleep(0.25)
    log=d("logs",c,ok=False)
    raise RuntimeError("marker not received: "+marker+" daemon: "+(log.stdout+log.stderr)[-1000:])
def main(image):
    prefix="hhf-rsyslog-"+secrets.token_hex(6);vol=prefix+"-logs";name=prefix+"-service"
    created=False;volume=False
    d("pull",PYTHON,timeout=180)
    try:
        d("volume","create",vol);volume=True
        d("run","-d","--name",name,"--network","none","--read-only","--cap-drop","ALL","--security-opt","no-new-privileges",
          "-v",f"{vol}:/var/log/hhf-rsyslog",image);created=True
        for _ in range(10):
            result=send(name,"tcp","valid","ready-marker",ok=False)
            if result.returncode==0:break
            time.sleep(0.5)
        else:raise RuntimeError("TCP listener unavailable")
        wait_mark(name,"ready-marker")
        send(name,"udp","valid","udp-marker"); send(name,"tcp","valid","tcp-marker")
        wait_mark(name,"udp-marker"); wait_mark(name,"tcp-marker")
        send(name,"udp","malformed","malformed-marker")
        send(name,"tcp","oversize","oversize-marker")
        # Malformed input may be rejected or parsed as legacy Syslog; it must not break JSON, fixed destination, or subsequent ingestion.
        send(name,"tcp","valid","healthy-after-malformed")
        before=wait_mark(name,"healthy-after-malformed")
        require(any("udp-marker" in p["message"] and p["program"]=="hhf-smoke" for p in before),"UDP data lost")
        require(any("tcp-marker" in p["message"] and p["program"]=="hhf-smoke" for p in before),"TCP data lost")
        require(all(len(r["message"])<=8192 for r in before),"oversize message exceeded configured limit")
        print("Synthetic malformed marker records:",sum("malformed-marker" in row["message"] for row in before),
              "oversize marker records:",sum("oversize-marker" in row["message"] for row in before),
              "maximum decoded message characters:",max(len(row["message"]) for row in before))
        require(d("exec",name,"sh","-ec","ls -1A /var/log/hhf-rsyslog").stdout.strip()=="messages.jsonl","unexpected log path or file")
        # HUP is asynchronous. Observe the renamed file descriptor disappear before sending new records.
        d("exec",name,"mv","/var/log/hhf-rsyslog/messages.jsonl","/var/log/hhf-rsyslog/messages.1.jsonl")
        fd_command='for fd in /proc/1/fd/*; do readlink "$fd" || true; done'
        require("/var/log/hhf-rsyslog/messages.1.jsonl" in d("exec",name,"sh","-ec",fd_command).stdout,
                "rotation precondition: original log file not open")
        started=time.monotonic()
        d("exec",name,"kill","-HUP","1")
        for _ in range(80):
            result=d("exec",name,"sh","-ec",fd_command)
            if "/var/log/hhf-rsyslog/messages.1.jsonl" not in result.stdout:break
            time.sleep(0.25)
        else:raise RuntimeError("HUP failed to close rotated file within 20 seconds")
        print("HUP closed original descriptor in",round(time.monotonic()-started,2),"seconds")
        send(name,"tcp","valid","after-hup-rotation")
        wait_mark(name,"after-hup-rotation")
        old=read(name,"messages.1.jsonl",True)
        require(any("tcp-marker" in row["message"] for row in old) and not any("after-hup-rotation" in row["message"] for row in old),"rotation old data changed")
        d("restart",name)
        for _ in range(10):
            result=send(name,"tcp","valid","after-restart",ok=False)
            if result.returncode==0:break
            time.sleep(0.5)
        else:raise RuntimeError("restart TCP unavailable")
        rows=wait_mark(name,"after-restart")
        require(any("after-hup-rotation" in row["message"] for row in rows),"restart lost current log")
        require(read(name,"messages.1.jsonl",True)==old,"restart changed rotated log")
        require(d("inspect","--format","{{.Config.User}} {{.HostConfig.ReadonlyRootfs}} {{json .HostConfig.CapDrop}} {{.HostConfig.NetworkMode}}",name).stdout.strip()=='1000:1000 true ["ALL"] none',"runtime sandbox differs")
        require(d("port",name).stdout.strip()=="","unexpected public port")
        require(d("exec",name,"sh","-ec","touch /should-refuse",ok=False).returncode!=0,"root unexpectedly writable")
        require(d("exec",name,"stat","-c","%a","/var/log/hhf-rsyslog/messages.jsonl").stdout.strip()=="600","wrong log file permissions")
        print("PASS private rootless UDP/TCP receipt, JSONL-safe malformed/oversize handling and healthy subsequent log, fixed destination, rename + HUP reopen, restart persistence, no public listener. No TLS/auth or automatic retention claim.")
    finally:
        if created:d("rm","-f",name,ok=False)
        if volume:d("volume","rm",vol,ok=False)
        require(not d("ps","-a","--filter",f"name={prefix}","--format","{{.Names}}").stdout.strip(),"container not cleaned")
        require(not d("volume","ls","--filter",f"name={prefix}","--format","{{.Name}}").stdout.strip(),"volume not cleaned")
if __name__=="__main__":
    require(len(sys.argv)==2,"pass exactly one local candidate image");main(sys.argv[1])
