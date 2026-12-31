"""Inside the sandbox: carry what a program sends to 127.0.0.1:3128 to the gateway's socket and back.

The sandbox has no network. A program there finds its proxy at that address, and this is all that listens. It decides nothing
and knows no secret: the gateway on the other side of the socket does (gatekeeper.py).
"""
import socket, sys, threading

PORT,SOCKET = 3128,"/run/gate/proxy.sock"

def carry(a,b):
    try:
        while (data := a.recv(65536)): b.sendall(data)
    except OSError: pass
    finally:
        for s,how in ((b,socket.SHUT_WR),(a,socket.SHUT_RD)):
            try: s.shutdown(how)
            except OSError: pass
def join(client):
    try: gate = socket.socket(socket.AF_UNIX); gate.connect(SOCKET)
    except OSError: client.close(); return
    back = threading.Thread(target=carry,args=(gate,client),daemon=True); back.start()
    carry(client,gate); back.join(); client.close(); gate.close()
def main():
    with socket.create_server(("127.0.0.1",PORT)) as listener:
        while True: threading.Thread(target=join,args=(listener.accept()[0],),daemon=True).start()

if __name__=="__main__": sys.exit(main())
