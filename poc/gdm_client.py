#!/usr/bin/env python3
import sys, time, os
import gi
gi.require_version('Gio','2.0'); gi.require_version('GLib','2.0')
from gi.repository import Gio, GLib

SVC='org.gnome.DisplayManager'
MPATH='/org/gnome/DisplayManager/Manager'
SPATH='/org/gnome/DisplayManager/Session'
UV=SVC+'.UserVerifier'

start=time.time()
def ts(): return '%.3f'%(time.time()-start)

def main():
    service = sys.argv[1] if len(sys.argv)>1 else 'su'
    user = sys.argv[2] if len(sys.argv)>2 else 'root'
    addr = None
    hold = '--hold' in sys.argv
    for a in sys.argv[3:]:
        if a.startswith('--address='): addr=a.split('=',1)[1]
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    if addr is None:
        print(ts(),'calling OpenReauthenticationChannel as uid',os.getuid(),'pid',os.getpid(),flush=True)
        try:
            r=bus.call_sync(SVC, MPATH, SVC+'.Manager','OpenReauthenticationChannel',
                            GLib.Variant('(s)',('hexxit',)), GLib.VariantType('(s)'),
                            Gio.DBusCallFlags.NONE, 15000, None)
            addr=r.unpack()[0]
            print(ts(),'channel address:',addr,flush=True)
        except GLib.Error as e:
            print(ts(),'Manager call failed:',e.message,flush=True); return 2
    else:
        print(ts(),'using supplied address',addr,flush=True)
    try:
        conn=Gio.DBusConnection.new_for_address_sync(addr, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT, None, None)
        print(ts(),'peer connection OK',flush=True)
    except GLib.Error as e:
        print(ts(),'peer connect failed:',e.message,flush=True); return 3
    loop=GLib.MainLoop()
    state={'done':False}
    def call(iface,method,params,cb=None,label='',timeout=10000):
        conn.call(None, SPATH, iface, method, params, None, Gio.DBusCallFlags.NONE, timeout, None, cb, label if label else method)
    def on_call(c,res,user_data):
        try:
            r=c.call_finish(res); print(ts(),'call ok',user_data,r.print_(True) if r else '',flush=True)
        except GLib.Error as e:
            print(ts(),'call err',user_data,e.message,flush=True)
    def answer(service_name, text):
        print(ts(),'ANSWER',service_name,repr(text),flush=True)
        call(UV,'AnswerQuery',GLib.Variant('(ss)',(service_name,text)),on_call,'AnswerQuery')
    def on_signal(c,sender,path,iface,sig,params,ud):
        vals=params.unpack()
        print(ts(),'SIGNAL',iface,sig,vals,flush=True)
        if sig in ('InfoQuery','SecretInfoQuery'):
            svc=vals[0]
            if hold:
                print(ts(),'HOLD not answering',flush=True)
                return
            # default answers: username for user prompts, empty otherwise
            q=vals[1].lower()
            if 'username' in q or 'login' in q: a=user
            else: a=''
            answer(svc,a)
        elif sig in ('VerificationComplete','VerificationFailed'):
            state['done']=True
            GLib.timeout_add(100, loop.quit)
        elif sig=='ServiceUnavailable':
            state['done']=True
            GLib.timeout_add(100, loop.quit)
    conn.signal_subscribe(None,None,None,None,None,Gio.DBusSignalFlags.NONE,on_signal,None)
    # probe interface
    try:
        r=conn.call_sync(None,'/org/gnome/DisplayManager/Session','org.freedesktop.DBus.Introspectable','Introspect',None,None,Gio.DBusCallFlags.NONE,3000,None)
        xml=r.unpack()[0]
        names=[l.strip() for l in xml.splitlines() if 'interface name=' in l]
        print(ts(),'interfaces:',names,flush=True)
    except GLib.Error as e:
        print(ts(),'introspect failed',e.message,flush=True)
    call(UV,'EnableExtensions',GLib.Variant('(as)',([SVC+'.UserVerifier.ChoiceList'],)),on_call,'EnableExtensions')
    print(ts(),'BeginVerificationForUser',service,user,flush=True)
    call(UV,'BeginVerificationForUser',GLib.Variant('(ss)',(service,user)),on_call,'BeginVerificationForUser')
    def timeout():
        print(ts(),'TIMEOUT done=',state['done'],flush=True)
        loop.quit(); return False
    GLib.timeout_add_seconds(40 if hold else 20,timeout)
    loop.run()
    print(ts(),'exit',flush=True)
    return 0
sys.exit(main())
