from __future__ import annotations
import json, logging, os, queue, threading, time, urllib.request, webbrowser, subprocess, sys
from pathlib import Path

try:
 from build_version import BUILD_NUMBER
except ImportError:
 BUILD_NUMBER=0
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk, ImageDraw
import pystray
from pypresence import Presence

APP_ID="1576363176843546745"
PROJECT="https://github.com/crysticatt/afk_discord_playtime_app"
RELEASES_API="https://api.github.com/repos/crysticatt/afk_discord_playtime_app/releases?per_page=30"
ART_URL="https://raw.githubusercontent.com/dev-hoehle/discord-badges/main/png/game_time_{}.png"
DATA=Path(os.environ.get("APPDATA",str(Path.home())))/"GameTimeGrinder"
ART=DATA/"badge-art"
BADGES=[
 ("Casual","casual_1_","1 hour"),("Recreational","recreational_1_","5 hours"),
 ("Dedicated","dedicated_1_","20 hours"),("Committed","committed_1_","75 hours"),
 ("Serious","serious_1_","150 hours"),("Devoted","devoted_1_","300 hours"),
 ("Seasoned","seasoned_1_","500 hours"),("Ironclad","ironclad_1_","1,000 hours"),
 ("Unshakeable","unshakeable_1_","2,000 hours"),("Eternal","eternal_1_","5,000+ hours")]
DEFAULT={"application_id":APP_ID,"rotation_minutes":5,"details":"Grinding those hours","show_button":True}

def settings_load():
 DATA.mkdir(parents=True,exist_ok=True)
 try:
  s=json.loads((DATA/"settings.json").read_text(encoding="utf-8"))
  if isinstance(s,dict): DEFAULT.update(s)
 except (OSError,ValueError): pass
 try: DEFAULT["rotation_minutes"]=max(1,min(1440,int(DEFAULT["rotation_minutes"])))
 except (ValueError,TypeError): DEFAULT["rotation_minutes"]=5
 if not str(DEFAULT.get("application_id","")).isdigit(): DEFAULT["application_id"]=APP_ID
 DEFAULT["details"]=str(DEFAULT.get("details",DEFAULT["details"]))[:128]
 return DEFAULT.copy()

def settings_save(s):
 p=DATA/"settings.json"; t=DATA/"settings.tmp"
 t.write_text(json.dumps(s,indent=2,ensure_ascii=False),encoding="utf-8"); t.replace(p)

def badge_file(key):
 ART.mkdir(parents=True,exist_ok=True); p=ART/(key+".png")
 if p.exists():
  try:
   with Image.open(p) as im: im.verify()
   return p
  except Exception: p.unlink(missing_ok=True)
 real_key=key.removesuffix("_1_")
 req=urllib.request.Request(ART_URL.format(real_key),headers={"User-Agent":"GameTimeGrinder/1.0"})
 with urllib.request.urlopen(req,timeout=12) as r: p.write_bytes(r.read())
 with Image.open(p) as im: im.verify()
 return p

def tray_image():
 im=Image.new("RGBA",(64,64),(0,0,0,0)); d=ImageDraw.Draw(im)
 d.rounded_rectangle((4,4,60,60),radius=12,fill="#34383f")
 d.polygon([(38,8),(51,20),(29,43),(22,36)],fill="#e6e9ee")
 d.polygon([(22,36),(32,46),(25,53),(15,43)],fill="#9ba3af")
 d.line((20,34,34,48),fill="#f0c46d",width=4)
 return im

class App:
 def __init__(self):
  self.cfg=settings_load(); self.i=0; self.paused=False
  self.deadline=time.monotonic()+self.cfg["rotation_minutes"]*60; self.left=0
  self.stop=threading.Event(); self.wake=threading.Event(); self.events=queue.Queue()
  self.rpc=None; self.images={}; self.session_start=int(time.time())
  self.tray=pystray.Icon("GameTimeGrinder",tray_image(),"Game Time Grinder",pystray.Menu(
   pystray.MenuItem("Open",lambda *_:self.events.put(("show",None)),default=True),
   pystray.MenuItem("Next badge",lambda *_:self.events.put(("next",None))),
   pystray.MenuItem("Pause / resume",lambda *_:self.events.put(("pause",None))),
   pystray.MenuItem("Reconnect",lambda *_:self.events.put(("reconnect",None))),
   pystray.Menu.SEPARATOR,pystray.MenuItem("Quit",lambda *_:self.events.put(("quit",None)))))
  self.root=tk.Tk(); self.root.title("Game Time Grinder"); self.root.geometry("600x545"); self.root.minsize(550,510)
  self.root.configure(bg="#f2f3f5"); self.root.protocol("WM_DELETE_WINDOW",self.on_close)
  self.style(); self.ui()
  self.worker=threading.Thread(target=self.presence,daemon=True)
  self.root.after(180,self.tick)
  threading.Thread(target=self.check_for_updates,daemon=True).start()

 def style(self):
  s=ttk.Style(self.root)
  try:s.theme_use("vista")
  except tk.TclError:s.theme_use("clam")
  s.configure("TFrame",background="#f2f3f5"); s.configure("White.TFrame",background="white")
  s.configure("TLabel",background="#f2f3f5",foreground="#22262c",font=("Segoe UI",10))
  s.configure("White.TLabel",background="white",foreground="#22262c",font=("Segoe UI",10))
  s.configure("Title.TLabel",font=("Segoe UI",18,"bold"))
  s.configure("Muted.TLabel",foreground="#68717b",font=("Segoe UI",9))
  s.configure("TButton",font=("Segoe UI",9),padding=(9,6))
  s.configure("TEntry",padding=4)

 def ui(self):
  head=ttk.Frame(self.root,padding=(20,17,20,10)); head.pack(fill="x")
  ttk.Label(head,text="Game Time Grinder",style="Title.TLabel").pack(anchor="w")
  ttk.Label(head,text="Badge art rotation for Discord Rich Presence",style="Muted.TLabel").pack(anchor="w",pady=(2,0))
  bar=ttk.Frame(self.root,padding=(20,0,20,10)); bar.pack(fill="x")
  self.dot=tk.Label(bar,text="●",bg="#f2f3f5",fg="#c18a2c"); self.dot.pack(side="left")
  self.status=ttk.Label(bar,text="Starting",font=("Segoe UI",9,"bold")); self.status.pack(side="left",padx=6)
  ttk.Label(bar,text="Minimize to tray",style="Muted.TLabel").pack(side="right")
  card=ttk.Frame(self.root,style="White.TFrame",padding=16); card.pack(fill="x",padx=20,pady=(0,10))
  self.art=ttk.Label(card,text="Loading badge…",style="White.TLabel"); self.art.pack(side="left")
  info=ttk.Frame(card,style="White.TFrame"); info.pack(side="left",fill="both",expand=True,padx=(18,0))
  ttk.Label(info,text="NOW SHOWING",style="Muted.TLabel").pack(anchor="w")
  self.name=ttk.Label(info,text="Casual",style="Title.TLabel"); self.name.pack(anchor="w",pady=(4,0))
  self.milestone=ttk.Label(info,text="1 hour",style="White.TLabel"); self.milestone.pack(anchor="w",pady=(3,8))
  self.timer=ttk.Label(info,text="Next in 05:00",style="White.TLabel"); self.timer.pack(anchor="w",pady=(0,10))
  buttons=ttk.Frame(info,style="White.TFrame"); buttons.pack(anchor="w")
  self.pause_btn=ttk.Button(buttons,text="Pause",command=self.toggle_pause); self.pause_btn.pack(side="left")
  ttk.Button(buttons,text="Next badge",command=self.next_badge).pack(side="left",padx=(6,0))
  bf=ttk.Frame(self.root,padding=(20,0,20,10)); bf.pack(fill="x")
  ttk.Label(bf,text="BADGE ART",style="Muted.TLabel").pack(anchor="w",pady=(0,5))
  grid=ttk.Frame(bf); grid.pack(fill="x"); self.tiles=[]
  for n,(label,_,__) in enumerate(BADGES):
   b=ttk.Button(grid,text=label,command=lambda x=n:self.select(x))
   b.grid(row=n//5,column=n%5,sticky="ew",padx=2,pady=2); grid.columnconfigure(n%5,weight=1); self.tiles.append(b)
  settings=ttk.LabelFrame(self.root,text="Settings",padding=10); settings.pack(fill="x",padx=20,pady=(0,10))
  ttk.Label(settings,text="Every (minutes)").grid(row=0,column=0,sticky="w")
  self.minutes=tk.StringVar(value=str(self.cfg["rotation_minutes"]))
  ttk.Entry(settings,textvariable=self.minutes,width=7).grid(row=0,column=1,sticky="w",padx=(7,15))
  ttk.Label(settings,text="Activity text").grid(row=0,column=2,sticky="w")
  self.details=tk.StringVar(value=self.cfg["details"])
  ttk.Entry(settings,textvariable=self.details,width=27).grid(row=0,column=3,sticky="ew",padx=(7,0))
  ttk.Label(settings,text="Application ID").grid(row=1,column=0,sticky="w",pady=(8,0))
  self.appid=tk.StringVar(value=self.cfg["application_id"])
  ttk.Entry(settings,textvariable=self.appid,width=24).grid(row=1,column=1,columnspan=2,sticky="w",padx=(7,15),pady=(8,0))
  self.show_button=tk.BooleanVar(value=bool(self.cfg.get("show_button",True)))
  ttk.Checkbutton(settings,text="Project button",variable=self.show_button).grid(row=1,column=3,sticky="w",pady=(8,0))
  settings.columnconfigure(3,weight=1)
  row=ttk.Frame(settings); row.grid(row=2,column=0,columnspan=4,sticky="ew",pady=(10,0))
  ttk.Button(row,text="Discord art assets",command=self.portal).pack(side="left")
  ttk.Button(row,text="Save",command=self.save).pack(side="right")
  foot=ttk.Frame(self.root,padding=(20,0,20,12)); foot.pack(fill="x")
  ttk.Label(foot,text="Close this window to keep it running in the tray.",style="Muted.TLabel").pack(anchor="w")
  ttk.Label(foot,text="This rotates custom art; Discord controls actual Game Time badge progress.",style="Muted.TLabel").pack(anchor="w",pady=(2,0))
  self.refresh()

 def refresh(self):
  name,key,milestone=BADGES[self.i]; self.name.configure(text=name); self.milestone.configure(text=milestone+" milestone")
  for n,b in enumerate(self.tiles): b.state(["pressed"] if n==self.i else ["!pressed"])
  try:
   p=badge_file(key)
   with Image.open(p) as im:
    im=im.convert("RGBA"); im.thumbnail((112,112),Image.Resampling.LANCZOS); photo=ImageTk.PhotoImage(im)
   self.images[key]=photo; self.art.configure(image=photo,text="")
  except Exception as e:
   self.art.configure(image="",text="Badge art\nneeds internet"); logging.warning("Art fetch failed for %s: %s",key,e)

 def select(self,n):
  self.i=n; self.reset_deadline(); self.refresh(); self.wake.set()
 def next_badge(self):
  self.i=(self.i+1)%len(BADGES); self.reset_deadline(); self.refresh(); self.wake.set()
 def reset_deadline(self):
  sec=self.cfg["rotation_minutes"]*60; self.deadline=time.monotonic()+sec
  if self.paused:self.left=sec
 def toggle_pause(self):
  if self.paused:
   self.paused=False; self.deadline=time.monotonic()+max(1,self.left); self.pause_btn.configure(text="Pause")
  else:
   self.paused=True; self.left=max(0,self.deadline-time.monotonic()); self.pause_btn.configure(text="Resume")
  self.wake.set()
 def save(self):
  try:
   minutes=int(self.minutes.get().strip()); aid=self.appid.get().strip(); details=self.details.get().strip()
   if not 1<=minutes<=1440: raise ValueError("Rotation must be 1–1440 minutes.")
   if not aid.isdigit(): raise ValueError("Application ID must be digits only.")
   if not details: raise ValueError("Activity text can't be blank.")
  except ValueError as e: messagebox.showerror("Check settings",str(e),parent=self.root); return
  changed=aid!=self.cfg["application_id"]
  self.cfg.update(rotation_minutes=minutes,application_id=aid,details=details[:128],show_button=self.show_button.get())
  settings_save(self.cfg); self.reset_deadline()
  if changed:self.events.put(("reconnect",None))
  self.wake.set(); messagebox.showinfo("Saved","Settings saved.",parent=self.root)
 def portal(self):
  aid=self.appid.get().strip() or APP_ID; webbrowser.open(f"https://discord.com/developers/applications/{aid}/rich-presence/assets")
 def set_status(self,text):
  self.status.configure(text=text); self.dot.configure(fg="#25845a" if "Connected" in text else "#c18a2c")
  self.tray.title="Game Time Grinder — "+text[:40]
 def tick(self):
  try:
   while True:
    event,_=self.events.get_nowait()
    if event=="show":self.show()
    elif event=="next":self.next_badge()
    elif event=="pause":self.toggle_pause()
    elif event=="reconnect":self.reconnect()
    elif event=="quit":self.quit()
    elif event=="refresh":self.refresh()
    elif event=="status":self.set_status(_)
    elif event=="update_available":self.offer_update(_)
    elif event=="update_status":self.set_status(_)
  except queue.Empty:pass
  rem=self.left if self.paused else max(0,self.deadline-time.monotonic()); sec=int(rem+0.999)
  self.timer.configure(text=("Paused · " if self.paused else "Next in ")+f"{sec//60:02d}:{sec%60:02d}")
  self.root.after(180,self.tick)

 def check_for_updates(self):
  """Find the newest Windows prerelease and offer a safe self-update."""
  try:
   req=urllib.request.Request(RELEASES_API,headers={"User-Agent":"GameTimeGrinder-Updater","Accept":"application/vnd.github+json"})
   with urllib.request.urlopen(req,timeout=15) as r: releases=json.loads(r.read().decode("utf-8"))
   candidates=[]
   for release in releases if isinstance(releases,list) else []:
    tag=str(release.get("tag_name",""))
    if not tag.startswith("windows-build-"): continue
    try: number=int(tag.rsplit("-",1)[1])
    except ValueError: continue
    asset=next((a for a in release.get("assets",[]) if a.get("name")=="GameTimeGrinder.exe" and a.get("browser_download_url")),None)
    if asset: candidates.append((number,asset["browser_download_url"],release.get("html_url",PROJECT)))
   if candidates:
    number,url,page=max(candidates,key=lambda x:x[0])
    if number>BUILD_NUMBER:self.events.put(("update_available",(number,url,page)))
  except Exception as e: logging.info("Update check failed: %s",e)

 def offer_update(self,info):
  number,url,page=info
  if not messagebox.askyesno("Update available",f"Game Time Grinder build {number} is available.\n\nInstall it now? The app will restart.",parent=self.root):
   return
  if not getattr(sys,"frozen",False):
   messagebox.showinfo("Update available",f"A new build is available:\n{page}\n\nRun the packaged EXE to use automatic updating.",parent=self.root)
   return
  self.set_status("Downloading update…")
  threading.Thread(target=self.download_and_install,args=(number,url),daemon=True).start()

 def download_and_install(self,number,url):
  try:
   current=Path(sys.executable).resolve()
   new_file=current.with_name("GameTimeGrinder.update.exe")
   req=urllib.request.Request(url,headers={"User-Agent":"GameTimeGrinder-Updater"})
   with urllib.request.urlopen(req,timeout=60) as r, open(new_file,"wb") as out:
    while True:
     block=r.read(1024*1024)
     if not block: break
     out.write(block)
   if new_file.stat().st_size<1_000_000: raise RuntimeError("Downloaded update is unexpectedly small.")
   bat=current.with_name("GameTimeGrinder-update.cmd")
   bat.write_text("@echo off\r\nsetlocal\r\ntimeout /t 2 /nobreak >nul\r\n:retry\r\nmove /y \""+str(new_file)+"\" \""+str(current)+"\" >nul 2>&1\r\nif errorlevel 1 (timeout /t 1 /nobreak >nul & goto retry)\r\nstart \"\" \""+str(current)+"\"\r\ndel \"%~f0\"\r\n",encoding="utf-8")
   flags=getattr(subprocess,"DETACHED_PROCESS",0x00000008)|getattr(subprocess,"CREATE_NO_WINDOW",0x08000000)
   subprocess.Popen(["cmd.exe","/c",str(bat)],cwd=str(current.parent),creationflags=flags,close_fds=True)
   self.events.put(("update_status","Restarting to finish update…"))
   self.root.after(250,self.quit)
  except Exception as e:
   logging.exception("Self-update failed")
   self.events.put(("update_status","Update failed — still running"))
   error_text=str(e)
   self.root.after(0,lambda msg=error_text:messagebox.showerror("Update failed",msg,parent=self.root))

 def on_close(self):
  """The window close button hides the app; it does not stop the tray app."""
  self.hide()
 def hide(self):
  self.root.withdraw()
  self.tray.title="Game Time Grinder — Running in system tray"
 def show(self):
  self.root.deiconify(); self.root.lift(); self.root.focus_force()
 def reconnect(self):
  if self.rpc:
   try:self.rpc.clear(); self.rpc.close()
   except Exception:pass
   self.rpc=None
  self.wake.set()
 def presence(self):
  while not self.stop.is_set():
   if self.rpc is None:
    self.events.put(("status","Connecting to Discord"))
    try:self.rpc=Presence(self.cfg["application_id"]); self.rpc.connect(); self.events.put(("status","Connected to Discord"))
    except Exception as e:
     logging.info("RPC connect: %s",e); self.events.put(("status","Waiting for Discord desktop")); self.wake.wait(5); self.wake.clear(); continue
   if not self.paused and time.monotonic()>=self.deadline:
    self.i=(self.i+1)%len(BADGES); self.reset_deadline(); self.events.put(("refresh",None))
   name,key,milestone=BADGES[self.i]
   payload={"details":self.cfg["details"],"state":f"Badge art rotation · {name} ({milestone})","large_image":key,"large_text":f"{name} · {milestone}","start":self.session_start}
   if self.cfg.get("show_button",True):payload["buttons"]=[{"label":"View project","url":PROJECT}]
   try:self.rpc.update(**payload)
   except Exception as e:
    logging.warning("Presence update: %s",e); self.events.put(("status","Connection lost — retrying")); self.reconnect(); self.wake.wait(2); self.wake.clear(); continue
   self.wake.wait(1); self.wake.clear()
  if self.rpc:
   try:self.rpc.clear(); self.rpc.close()
   except Exception:pass
 def quit(self):
  self.stop.set(); self.wake.set()
  try:self.tray.stop()
  except Exception:pass
  self.root.after(50,self.root.destroy)
 def run(self):
  self.worker.start(); self.tray.run_detached(); self.root.mainloop()

def main():
 DATA.mkdir(parents=True,exist_ok=True); logging.basicConfig(filename=DATA/"app.log",level=logging.INFO,encoding="utf-8")
 App().run()
if __name__=="__main__":main()
