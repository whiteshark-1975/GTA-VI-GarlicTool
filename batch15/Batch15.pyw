import contextlib
from math import ceil
from dataclasses import dataclass
from datetime import datetime
from time import monotonic
import json
import os
from pathlib import Path
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from local_paths import app_root, private_root, read_animal_workspace_pointer, startup_storage_issues


def check_startup_storage(root, history=None, *, first_start=False):
    while True:
        try:
            issues=startup_storage_issues(history() if history is not None else None)
            if first_start and not issues:
                shuttle=app_root()/"shuttle"
                if not any((shuttle/name).is_file() for name in ("config.py","config.example.py")):
                    issues=((shuttle,"Shuttle config files are missing. Extract the complete app folder."),)
        except (AttributeError,TypeError,OSError):
            issues=((private_root(),"The local storage configuration could not be read."),)
        if not issues:
            return True
        details="\n\n".join(f"{folder}\n{reason}" for folder,reason in issues)
        if not messagebox.askretrycancel(
                "Local storage unavailable",
                f"Shuttle needs write access to its local folders.\n\n{details}\n\n"
                "Choose Cancel, then extract or move the complete app folder to a writable location "
                "such as Documents. If you have fixed the folder permissions, choose Retry.",
                parent=root):
            return False


if __name__=="__main__":
    startup_root=tk.Tk()
    startup_root.withdraw()
    if not check_startup_storage(startup_root,first_start=True):
        startup_root.destroy()
        raise SystemExit(1)

try:
    import batch as b
    if __name__=="__main__":
        b.initialize_local_configs()
    import connection
except Exception:
    if __name__=="__main__":
        messagebox.showerror("Could not start Shuttle",
                             "The local Shuttle configuration or runtime could not be loaded. "
                             "Check that the complete app is extracted and its config files are readable.",
                             parent=startup_root)
        startup_root.destroy()
        raise SystemExit(1) from None
    raise
from handshake import Handshake
import priority_status
from shuttle_control import Monitor
from transfer_queue import Request, TransferQueue
import workflow
import builder_ui_state as builder_state
import upload_list_preview as preview
import upload_list_transfer as upload_list
import save_archive
import profile_backups

TRANSFER_MODES = frozenset({"quick-download", "quick-send", "moses-send", "send", "single-send"})
SHUTTLE_MODES = TRANSFER_MODES | {"check", "encrypt", "quick-retry", "quick-open", "single-prepare"}
LATEST_SESSION = "Latest download"
DONOR_SESSION = "15-slot donor"
AUTOSAVE = "sdimg_sce_sdmemory"
DEVELOPER_FLAG = "-devlopper"
INBOX_COMPLETION_MODES = frozenset({"quick-download","quick-retry"})


@dataclass(frozen=True)
class InboxCompletion:
    message: str
    identity: tuple[str,tuple[str,...]] | None

STATUS_NEUTRAL = "#bccfe7"
STATUS_GOOD = "#71efba"
STATUS_WARN = "#ffce80"
STATUS_BAD = "#ff8b89"
CONSOLE_LABELS = {
    "offline": ("PS5 offline", STATUS_WARN),
    "unknown": ("PS5 status unknown", STATUS_WARN),
    "online_unknown": ("PS5 online · Pairing unknown", STATUS_NEUTRAL),
    "saved": ("PS5 online · Pairing saved", STATUS_NEUTRAL),
    "needs_pairing": ("PS5 online · Pairing needed", STATUS_WARN),
    "paired": ("PS5 paired", STATUS_GOOD),
}


def local_runtime_missing():
    try:
        return not Path(connection.sh.C.ENGINE_PYTHON).is_file()
    except (AttributeError, TypeError, OSError):
        return True


def account_check_error():
    try:
        if not Path(connection.sh.C.ENGINE_PYTHON).is_file():
            return "Local Shuttle runtime missing. Account not checked. No new sign-in needed for this error."
    except (AttributeError, TypeError, OSError):
        pass
    return "Local Shuttle status unavailable. PS5 connection not confirmed."


def sign_in_allowed(data,available,*,manual=False):
    if not available or data.get("error"):
        return False
    sign_in=data.get("signin")
    if sign_in is None:
        sign_in={}
    if not isinstance(sign_in,dict):
        return False
    retry_in=sign_in.get("retryIn")
    if retry_in is not None and (type(retry_in) is not int or retry_in!=0):
        return False
    phase=sign_in.get("status")
    if phase not in (None,"idle") and not (manual and phase=="error"):
        return False
    if data.get("refused") is True:
        return manual
    return data.get("signedIn") is False and data.get("stored") is False


def confirmed_signed_out(data, available):
    return sign_in_allowed(data,available)


def account_status(garlic, *, available=True):
    if not available:
        return "Unavailable", STATUS_WARN
    if garlic.get("refused") is True:
        return "Sign-in refused", STATUS_BAD
    if garlic.get("signedIn") is True:
        return "Signed in", STATUS_GOOD
    signin=garlic.get("signin")
    if isinstance(signin,dict) and signin.get("status") in ("starting","waiting","cooling"):
        return "Checking…", STATUS_NEUTRAL
    if garlic.get("error"):
        return "Unavailable", STATUS_WARN
    if isinstance(signin,dict) and signin.get("status")=="error":
        return "Sign-in failed", STATUS_WARN
    if garlic.get("signedIn") is False:
        return "Signed out", STATUS_WARN
    return "Unknown", STATUS_NEUTRAL


class Window:
    def __init__(self, root, *, args=()):
        self.root=root
        self.developer_mode=DEVELOPER_FLAG in args
        job_args=[arg for arg in args if arg!=DEVELOPER_FLAG]
        self.prepared_job_name=Path(job_args[0]).name if self.developer_mode and len(job_args)==1 else ""
        self.busy=False
        self.monitoring=False
        self.workspace_loaded=False
        self.view="home"
        self.summary_pending=False
        self.summary={}
        self.slot_dialog=None
        self.slot_popup_open=None
        self.slot_checks={}
        self.slot_titles={}
        self.slot_times={}
        self.history_records={}
        self.history_displayed_record=None
        self.history_request=0
        self.history_cancel=threading.Event()
        self.history_compare_request=0
        self.history_compare_cancel=threading.Event()
        self.download_users={}
        self.download_picker=None
        self.download_preference_loaded=False
        self.pending_slot_picker=None
        self.home_summary_epoch=0
        self.moses_data={}
        self.moses_return="home"
        self.single_target=None
        self.single_slots={}
        self.single_slot_details={}
        self.single_users={}
        self.single_owner=None
        self.single_source=None
        self.single_ready=None
        self.upload_preview_rows=[]
        self.upload_preview_editing=None
        self.upload_preview_file=None
        self.upload_preview_metadata=None
        self.upload_preview_exporting=False
        self.upload_preview_export_path=None
        self.upload_preview_export_checks=set()
        self.upload_preview_job=None
        self.upload_preview_encrypted=False
        self.upload_preview_verified_source=None
        self.upload_preview_target=None
        self.upload_preview_target_label=""
        self.events=queue.Queue()
        self.transfer_queue=TransferQueue()
        self.transfer_monitor=Monitor()
        self.engine_active=False
        self.transfer_timer=None
        self.transfer_read_running=False
        self.transfer_cancel_running=False
        self.transfer_cancel_token=None
        self.transfer_epoch=0
        self.transfer_status_epoch=None
        self.priority_read_running=False
        self.priority_read_again=False
        self.priority_ready=False
        self.priority_fail_count=0
        self.account_evidence=None
        self.account_check_current=False
        self.account_epoch=0
        self.account_display=("Checking…",STATUS_NEUTRAL)
        self.verified_username=""
        self.pairing_unavailable_source=None
        self.missing_pairing_source=None
        self.pairing_running=False
        self.pairing_attempted=False
        self.console_pair_prompt=False
        self.console_power_prompt=False
        self.console_download_stopped=False
        self.health_probe_running=False
        self.health_probe_again=False
        self.health_timer=None
        self.recent_badge=None
        self.badge_generation=0
        self.garlic_login_running=False
        self.garlic_login_reading=False
        self.garlic_login_timer=None
        self.garlic_auto_sign_in_failed=False
        self.setup_window=None
        self.setup_can_sign_in=False
        self.setup_pairing_note=""
        self.setup_refreshing=False
        self.console_observation=None
        self.queued_run=None
        self.job=None
        self.link=None
        self.cached=False
        self.mode=""
        self.checked_source=None
        self.source=b.DEFAULT
        self.rows={}
        self.badges={}
        self.states={}
        self.active_slot=None
        root.configure(bg="#101927")
        root.protocol("WM_DELETE_WINDOW",self.close)
        style=ttk.Style()
        style.theme_use("clam")
        style.configure(".",background="#101927",foreground="#edf5ff",font=("Segoe UI",10))
        style.configure("TButton",background="#253950",borderwidth=0,padding=(8,4))
        style.map("TButton",background=[("active","#34516e")],foreground=[("disabled","#768698")])
        style.configure("Go.TButton",background="#52e1cf",foreground="#081520")
        style.map("Go.TButton",background=[("active","#98f5e8"),("disabled","#243345")])
        style.configure("TEntry",fieldbackground="#182638",foreground="white",insertcolor="white",padding=4)
        style.configure("TCombobox",padding=(6,4),bordercolor="#54728c",arrowsize=15)
        style.map("TCombobox",
                  fieldbackground=[("disabled","#182638"),("readonly","#101927")],
                  foreground=[("disabled","#b4c6da"),("readonly","#ffffff")],
                  background=[("active","#34516e"),("readonly","#253950")],
                  arrowcolor=[("disabled","#b4c6da"),("readonly","#52e1cf")],
                  bordercolor=[("focus","#52e1cf"),("active","#87eae1")],
                  selectbackground=[("disabled","#182638"),("focus","#52e1cf"),("readonly","#101927")],
                  selectforeground=[("disabled","#b4c6da"),("focus","#081520"),("readonly","#ffffff")])
        for option,color in (("background","#101927"),("foreground","#ffffff"),
                             ("selectBackground","#52e1cf"),("selectForeground","#081520")):
            root.option_add("*TCombobox*Listbox."+option,color)
        style.configure("Card.TFrame",background="#182638")
        style.configure("Card.TLabel",background="#182638")
        style.configure("Moses.Treeview",background="#192a3f",fieldbackground="#192a3f",foreground="#edf5ff",rowheight=24,borderwidth=0)
        style.configure("Moses.Treeview.Heading",background="#253950",foreground="#bccfe7",font=("Segoe UI",9,"bold"),relief="flat")
        style.map("Moses.Treeview.Heading",background=[("active","#253950")])
        self.runtime_missing=local_runtime_missing()
        self.build_service_status()
        self.build_console_instructions()
        self.home=ttk.Frame(root,padding=(24,10))
        self.moses=ttk.Frame(root,padding=(24,10))
        self.single=ttk.Frame(root,padding=(24,8))
        self.upload_preview=ttk.Frame(root,padding=(24,8))
        self.history=ttk.Frame(root,padding=(24,10))
        self.workspace=ttk.Frame(root)
        self.build_home()
        if self.developer_mode:
            self.build_moses()
        self.build_single()
        self.build_upload_list_preview()
        self.build_history()
        self.size_window((1000,820),(840,735))
        root.resizable(False,False)
        self.show_home()
        root.after(100,self.poll)
        root.after(12000,self.monitor)
        root.after(50,self.tick_garlic)
        root.after(80,self.start_garlic_login)
        self.schedule_transfer_status(immediate=True)

    def reserved_label(self,parent,*,lines=2,style="TLabel",frame_style="TFrame",**options):
        area=ttk.Frame(parent,style=frame_style)
        label=ttk.Label(area,style=style,justify="left",anchor="nw",**options)
        label.configure(text="\n"*(lines-1))
        area.configure(height=label.winfo_reqheight())
        area.pack_propagate(False)
        label.pack(fill="both",expand=True)
        label.configure(text="")
        area.bind("<Configure>",lambda event:label.configure(wraplength=max(1,event.width-2)))
        return area,label

    @staticmethod
    def reserve_progress(parent):
        area=ttk.Frame(parent)
        progress=ttk.Progressbar(area,mode="indeterminate")
        area.configure(height=progress.winfo_reqheight())
        area.pack_propagate(False)
        area.pack(fill="x")
        return progress

    def build_service_status(self):
        panel=ttk.Frame(self.root,padding=(24,8,24,0))
        panel.pack(fill="x")
        row=ttk.Frame(panel)
        row.pack(fill="x")
        self.garlic_light=tk.Canvas(row,width=16,height=16,bg="#101927",highlightthickness=0)
        self.garlic_light.pack(side="left",padx=(0,5))
        self.light_dot=self.garlic_light.create_oval(2,2,14,14,fill="#bccfe7",outline="")
        self.garlic_label=ttk.Label(row,text="Garlic service · Checking…",font=("Segoe UI",10,"bold"),foreground=STATUS_NEUTRAL)
        self.garlic_label.pack(side="left")
        self.garlic_interval=ttk.Label(row,text="",foreground="#bccfe7")
        self.garlic_interval.pack(side="left",padx=(8,0))
        self.queue_opt=tk.BooleanVar(value=False)
        self.queue_option=ttk.Checkbutton(row,text="Queue while unavailable",
                                         variable=self.queue_opt,command=self.refresh)
        self.queue_option.pack(side="right")
        identity=ttk.Frame(panel)
        identity.pack(fill="x")
        self.garlic_login=ttk.Label(identity,text="Garlic account · Checking…",font=("Segoe UI",10,"bold"),
                                    foreground=STATUS_NEUTRAL,wraplength=390)
        self.garlic_login.pack(side="left")
        self.pairing_status=ttk.Label(identity,text="PS5 pairing · Unknown",foreground=STATUS_NEUTRAL)
        self.pairing_status.pack(side="right")
        notes=ttk.Frame(panel)
        notes.pack(fill="x")
        notes.columnconfigure(0,weight=1,uniform="status-note")
        notes.columnconfigure(1,weight=1,uniform="status-note")
        account_area,self.garlic_account_detail=self.reserved_label(notes,foreground=STATUS_WARN)
        account_area.grid(row=0,column=0,sticky="ew",padx=(0,8))
        detail_area,self.garlic_detail=self.reserved_label(notes,foreground=STATUS_NEUTRAL)
        detail_area.grid(row=0,column=1,sticky="ew")
        self.handshake=Handshake(panel)
        self.handshake.pack(fill="x")
        self.handshake.reset()
        self.build_transfer_feedback(panel)

    def build_transfer_feedback(self,parent):
        panel=ttk.Frame(parent,style="Card.TFrame",padding=(10,5))
        panel.pack(fill="x",pady=(4,0))
        panel.columnconfigure(0,weight=1)
        self.transfer_cancel_button=ttk.Button(panel,text="Cancel pending wait",command=self.cancel_transfer_wait)
        self.transfer_cancel_button.grid(row=0,column=1,sticky="e")
        # Keep the application body anchored as transfer feedback changes.
        area,self.transfer_line=self.reserved_label(panel,lines=1,style="Card.TLabel",
                                                     frame_style="Card.TFrame",foreground="#edf5ff")
        self.transfer_line.configure(text="Checking Shuttle activity…")
        area.grid(row=0,column=0,sticky="ew",padx=(0,8))
        self.transfer_priority=ttk.Label(panel,text="Priority · Unknown",style="Card.TLabel",
                                         foreground="#bccfe7",wraplength=550,justify="left")
        self.transfer_priority.grid(row=1,column=1,sticky="e")
        note_area,self.transfer_cancel_note=self.reserved_label(panel,lines=1,style="Card.TLabel",
                                                                frame_style="Card.TFrame",foreground="#87eae1")
        note_area.grid(row=1,column=0,sticky="ew",padx=(0,8))
        queue_area,self.queue_text=self.reserved_label(panel,lines=1,style="Card.TLabel",
                                                       frame_style="Card.TFrame",foreground="#87eae1")
        queue_area.grid(row=2,column=0,sticky="ew")
        self.queue_cancel=ttk.Button(panel,text="Cancel queued action",command=self.cancel_queue)
        self.queue_cancel.grid(row=2,column=1,sticky="e")

    def build_console_instructions(self):
        panel=ttk.Frame(self.root,style="Card.TFrame",padding=(12,7))
        panel.pack(side="bottom",fill="x",padx=24,pady=(0,6))
        header=ttk.Frame(panel,style="Card.TFrame")
        header.pack(fill="x")
        ttk.Label(header,text="PS5 instructions",style="Card.TLabel",
                  font=("Segoe UI",10,"bold")).pack(side="left")
        self.console_state=ttk.Label(header,style="Card.TLabel",font=("Segoe UI",9,"bold"))
        self.console_state.pack(side="right")
        area,self.console_instruction=self.reserved_label(panel,style="Card.TLabel",frame_style="Card.TFrame",
                                                          foreground=STATUS_NEUTRAL)
        area.pack(fill="x",pady=(3,0))

    def refresh_console_instructions(self):
        downloading=self.busy and self.mode=="quick-download"
        paired=self.link is not None and self.checked_source==self.source and self.link.paired
        observation=getattr(self,"console_observation",None)
        if downloading and getattr(self,"download_picker",None) is not None:
            label,color="Action required · Choose profile",STATUS_WARN
            message="Choose a PS5 profile under From, then click Continue to download."
        elif self.console_power_prompt:
            label,color="Action required · Download" if downloading else "Action required",STATUS_WARN
            message="Briefly press the PS5 power button now. Do not hold it or disconnect power."
        elif self.console_pair_prompt:
            label,color="Action required · Pairing",STATUS_WARN
            message=connection.PAIR_WAIT
        elif self.pairing_running or (self.busy and self.mode=="check"):
            label,color="Checking pairing",STATUS_NEUTRAL
            message="Wait for Shuttle to check the console. Pairing instructions will appear here if needed."
        elif downloading:
            label,color="Downloading",STATUS_NEUTRAL
            message="Follow the status above. Shuttle will show any console action here."
        elif self.console_download_stopped:
            label,color="Download stopped",STATUS_BAD
            message="Review the download status above before trying again."
        elif observation is not None:
            label,color=self.console_observation_label(observation)
            message=observation.note or "No console action is needed."
        elif self.missing_pairing_source==self.source:
            label,color="Pairing needed",STATUS_WARN
            message="Shuttle will show the Data Transfer instructions when pairing starts."
        elif self.pairing_unavailable_source==self.source:
            label,color="Pairing unavailable",STATUS_WARN
            message="Review the connection status and check that your PS5 is available."
        elif paired:
            label,color="Paired",STATUS_GOOD
            message="No console action is needed."
        else:
            label,color="Waiting",STATUS_NEUTRAL
            message="Shuttle will display console instructions here when you need them."
        self.console_state.configure(text=label,foreground=color)
        self.console_instruction.configure(text=message)

    @property
    def shuttle_busy(self):
        return self.engine_active or self.transfer_cancel_running

    def schedule_transfer_status(self,*,immediate=False):
        if self.transfer_timer is not None:
            self.root.after_cancel(self.transfer_timer)
        active=self.shuttle_busy or (self.busy and self.mode in TRANSFER_MODES)
        self.transfer_timer=self.root.after(0 if immediate else 2000 if active else 8000,self.read_transfer_status)

    def read_transfer_status(self):
        self.transfer_timer=None
        if self.transfer_read_running:
            return
        self.transfer_read_running=True
        epoch=self.transfer_epoch

        def read():
            try:
                status=self.transfer_monitor.snapshot()
            except (Exception,SystemExit):
                status=None
            self.events.put(("transfer_snapshot",(epoch,status)))

        threading.Thread(target=read,daemon=True).start()

    def read_priority_status(self):
        if not self.priority_ready:
            return
        if self.priority_read_running:
            self.priority_read_again=True
            return
        self.priority_read_running=True
        epoch=self.account_epoch
        if self.account_evidence is not None and not self.verified_username:
            self.transfer_priority.configure(text="Priority · Checking…",foreground=STATUS_NEUTRAL)

        def read():
            self.events.put(("priority_status",(epoch,priority_status.dashboard_probe())))

        threading.Thread(target=read,daemon=True).start()

    def show_priority_status(self,epoch,result):
        self.priority_read_running=False
        if self.priority_read_again:
            self.priority_read_again=False
            self.read_priority_status()
            return
        state,label,username=result
        if epoch==self.account_epoch and self.account_evidence is not None:
            expected_username=self.account_evidence[0]
            verified=(username if isinstance(username,str) and username.isprintable()
                      and (not expected_username or username==expected_username) else "")
            recent=getattr(self,"recent_badge",None)
            if verified:
                self.recent_badge=(verified,monotonic()+300)
            elif username:
                self.recent_badge=None
            elif recent and monotonic()<recent[1] and (not expected_username or recent[0]==expected_username):
                verified=recent[0]
            self.verified_username=verified
            self.render_garlic_login()
            if expected_username and username and not verified:
                label,color="Priority unavailable",STATUS_WARN
            else:
                color={"active":STATUS_GOOD,"inactive":STATUS_NEUTRAL,"unavailable":STATUS_WARN}[state]
            self.transfer_priority.configure(text=label,foreground=color)
        if state=="unavailable":
            self.priority_fail_count+=1
            delay=5000 if self.priority_fail_count<6 else 120000
        else:
            self.priority_fail_count=0
            delay=300000
        self.root.after(delay,self.read_priority_status)

    def read_priority_after_login(self,garlic):
        garlic=garlic if isinstance(garlic,dict) else {}
        if garlic.get("signedIn") is True and garlic.get("refused") is not True:
            self.priority_ready=True
            self.read_priority_status()
            return
        self.priority_ready=False
        self.priority_fail_count=0

    def show_transfer_snapshot(self,status):
        if not isinstance(status,dict):
            self.transfer_cancel_token=None
            self.transfer_line.configure(text="Shuttle status unavailable.")
            self.console_power_prompt=False
            return
        was_active=self.engine_active
        self.engine_active=status.get("active") is True
        self.transfer_cancel_token=(status.get("cancel_token")
                                    if self.engine_active and not self.transfer_cancel_running else None)
        line=status.get("line") or "Shuttle idle."
        if (self.busy and self.mode=="quick-download" and not self.engine_active
                and line.rstrip(".")=="Shuttle idle"):
            line="Download requested. Waiting for local Shuttle status."
        self.transfer_line.configure(text=line)
        self.console_power_prompt=(self.engine_active and status.get("need_power") is True
                                   and not (self.busy and self.mode=="quick-open"))
        if self.engine_active and not was_active and not self.transfer_cancel_running:
            self.transfer_cancel_note.grid_remove()

    def cancel_transfer_wait(self):
        token=self.transfer_cancel_token
        if token is None or not self.engine_active or self.transfer_cancel_running:
            return
        self.transfer_epoch+=1
        self.transfer_cancel_running=True
        self.transfer_cancel_token=None
        self.transfer_cancel_note.configure(text="Requesting cancellation…")
        self.transfer_cancel_note.grid()
        self.refresh()

        def cancel():
            try:
                result=self.transfer_monitor.cancel(token)
            except (Exception,SystemExit):
                result="Cancellation could not be confirmed. Check Shuttle."
            self.events.put(("transfer_cancel",result))

        threading.Thread(target=cancel,daemon=True).start()

    def close(self):
        if self.busy or self.transfer_cancel_running or self.engine_active or getattr(self,"upload_preview_exporting",False):
            messagebox.showwarning(
                "Shuttle is busy",
                "A job is still active. Wait for it to finish or cancel the wait before closing. "
                "Closing Shuttle stops its local workers.",
                parent=self.root,
            )
            return
        if (hasattr(self,"upload_preview_dirty")
                and (self.builder_form_dirty() or (self.upload_preview_dirty and not self.upload_preview_draft_kept))
                and not messagebox.askyesno(
                "Close with unsaved changes?", "Save the current list first if you want to keep these edits.",
                default="no",parent=self.root)):
            return
        self.transfer_queue.cancel()
        self.root.destroy()

    def tick_garlic(self):
        self.health_timer=None
        self.probe_garlic()

    def schedule_garlic(self):
        if self.health_timer is not None:
            self.root.after_cancel(self.health_timer)
        interval=30 if self.transfer_queue.pending else 60
        self.health_due=monotonic()+interval
        self.countdown_garlic()

    def countdown_garlic(self):
        remaining=self.health_due-monotonic()
        if remaining<=0:
            self.tick_garlic()
            return
        seconds=ceil(remaining)
        self.garlic_interval.configure(text=f"Recheck in {seconds} sec")
        self.health_timer=self.root.after(ceil((remaining-seconds+1)*1000),self.countdown_garlic)

    def probe_garlic(self,*,fresh=False):
        self.schedule_garlic()
        if self.health_probe_running:
            self.health_probe_again |= fresh
            return
        self.health_probe_running=True
        self.garlic_light.itemconfigure(self.light_dot,fill=STATUS_NEUTRAL)
        self.garlic_label.configure(text="Garlic service · Checking…",foreground=STATUS_NEUTRAL)
        self.garlic_detail.configure(text="")

        def check():
            try:
                from garlic_status import probe
                state,detail=probe()
            except (Exception,SystemExit):
                state,detail="unknown","Garlic status is unavailable."
            self.events.put(("garlic_health",(state,detail)))

        threading.Thread(target=check,daemon=True).start()

    def render_garlic_login(self):
        label,color=self.account_display
        suffix=f" · {self.verified_username}" if self.verified_username else ""
        self.garlic_login.configure(text=f"Garlic account · {label}{suffix}",foreground=color)

    def show_garlic_login(self,garlic,*,available=True):
        garlic=garlic if isinstance(garlic,dict) else {}
        self.setup_can_sign_in=sign_in_allowed(garlic,available,manual=True)
        status=account_status(garlic,available=available)
        self.account_check_current=available and status[0]=="Signed in" and not garlic.get("error")
        recent=getattr(self,"recent_badge",None)
        if recent:
            name,deadline=recent
            reported=garlic.get("username")
            conflict=isinstance(reported,str) and reported.strip() and reported.strip()!=name
            if (garlic.get("refused") or conflict or monotonic()>=deadline
                    or (available and garlic.get("signedIn") is False and not garlic.get("error"))):
                self.recent_badge=None
                self.verified_username=""
            elif status[0] in ("Unknown","Unavailable","Checking…"):
                # Display only. Never infer engine readiness from a separate account check.
                if self.account_evidence is not None:
                    self.account_epoch+=1
                    self.account_evidence=None
                self.account_display=("Recently verified",STATUS_WARN)
                self.verified_username=name
                self.render_garlic_login()
                return
        self.account_display=status
        evidence=None
        if self.account_display[0]=="Signed in":
            username=garlic.get("username")
            expected_username=username.strip() if isinstance(username,str) else ""
            evidence=(expected_username,garlic.get("credentialSource"),garlic.get("stored"),garlic.get("devKey"))
        if evidence!=self.account_evidence:
            self.account_evidence=evidence
            self.account_epoch+=1
            self.verified_username=""
            if evidence is not None:
                self.transfer_priority.configure(text="Priority · Unknown",foreground=STATUS_NEUTRAL)
        if evidence is None:
            unavailable=self.account_display[0] in ("Unavailable","Signed out","Sign-in refused")
            self.transfer_priority.configure(text="Priority · Unavailable" if unavailable else "Priority · Unknown",
                                             foreground=STATUS_WARN if unavailable else STATUS_NEUTRAL)
        if getattr(self,"recent_badge",None) and evidence is not None:
            self.verified_username=self.recent_badge[0]
        self.render_garlic_login()

    def show_account_detail(self,detail):
        self.garlic_account_detail.configure(text=detail or "")

    def show_account_badge(self, result):
        name, verified, priority = result
        self.recent_badge=(name,monotonic()+300) if verified and name else None
        self.verified_username=name if verified else ""
        label = "Signed in" if verified else "Saved · Unverified" if name else "Unavailable"
        suffix = f" · {name}" if name else ""
        self.garlic_login.configure(text=f"Garlic account · {label}{suffix}",
                                    foreground=STATUS_GOOD if verified else STATUS_WARN)
        self.transfer_priority.configure(text=priority[1],
            foreground={"active":STATUS_GOOD,"inactive":STATUS_NEUTRAL}.get(priority[0],STATUS_WARN))
        if self.runtime_missing:
            self.show_account_detail("Local Shuttle runtime missing. PS5 transfers unavailable.")

    def check_slow_badge(self, generation):
        # A delayed engine check is not evidence that the account signed out.
        if generation != self.badge_generation or not self.garlic_login_running:
            return
        self.garlic_login.configure(text="Garlic account · Verifying with Garlic…",foreground=STATUS_NEUTRAL)
        def read_badge():
            result=priority_status.account_display_only()
            self.events.put(("slow_badge",(generation,result)))
        threading.Thread(target=read_badge,daemon=True).start()
        self.root.after(12000,lambda:self.expire_badge(generation))

    def expire_badge(self,generation):
        if generation==self.badge_generation and self.garlic_login_running:
            self.garlic_login.configure(text="Garlic account · Verification delayed",foreground=STATUS_WARN)

    def apply_slow_badge(self,generation,result):
        if generation!=self.badge_generation or not self.garlic_login_running:
            return
        self.badge_generation+=1
        self.show_account_badge(result)
        if result[1] and not self.garlic_account_detail.cget("text"):
            self.show_account_detail("Garlic account verified. Local Shuttle check still pending.")

    def start_garlic_login(self,*,manual=False):
        if self.garlic_login_running or self.garlic_login_reading:
            return
        if self.garlic_login_timer is not None:
            self.root.after_cancel(self.garlic_login_timer)
            self.garlic_login_timer=None
        self.garlic_login_running=True
        self.badge_generation+=1
        generation=self.badge_generation
        if not local_runtime_missing():
            self.root.after(2000,lambda:self.check_slow_badge(generation))
        else:
            self.root.after(12000,lambda:self.expire_badge(generation))
        if self.account_display[0] in ("Unknown","Checking…"):
            self.garlic_login.configure(text="Garlic account · Checking…",foreground=STATUS_NEUTRAL)

        def work():
            try:
                if not Path(connection.sh.C.ENGINE_PYTHON).is_file():
                    self.events.put(("account_badge",priority_status.account_display_only()))
                    return
                state=connection.ensure_garlic(lambda msg:self.events.put(("garlic_login_progress",msg)),retry=manual)
                self.events.put(("garlic_login",state.get("garlic") or {}))
            except (Exception,SystemExit) as exc:
                detail=str(exc) if isinstance(exc,b.Blocked) else account_check_error()
                self.events.put(("garlic_login",{"signedIn":False,"error":detail}))

        threading.Thread(target=work,daemon=True).start()

    def read_garlic_login(self,*,passive=False):
        self.garlic_login_timer=None
        if self.garlic_login_running:
            self.garlic_login_timer=self.root.after(2000,self.read_garlic_login)
            return
        if getattr(self,"garlic_login_reading",False):
            return
        self.garlic_login_reading=True
        source=self.source if passive else None

        def check():
            available=False
            pairing=None
            state=None
            try:
                if not connection.sh.engine_listening():
                    garlic={"error":account_check_error()}
                else:
                    state=connection.sh.api("GET","/api/state")
                    garlic=state.get("garlic")
                    available=isinstance(garlic,dict) and type(garlic.get("signedIn")) is bool
                    if not available:
                        garlic={"error":account_check_error()}
            except (Exception,SystemExit):
                garlic={"error":account_check_error()}
            if passive:
                try:
                    pairing=connection.observe_console(state)
                except (Exception,SystemExit):
                    pairing=connection.ConsoleObservation("unknown","The console or saved pairing could not be checked. Try Refresh connection.")
            if passive:
                self.events.put(("setup_refresh",(garlic,available,source,pairing)))
            else:
                self.events.put(("garlic_login_state",(garlic,available)))

        threading.Thread(target=check,daemon=True).start()

    def show_queue_status(self,message):
        self.queue_text.configure(text=message)

    def cancel_queue(self):
        ticket=self.transfer_queue.cancel()
        if ticket:
            self.show_queue_status(f"Cancelled · {ticket.label}")
            self.schedule_garlic()
        self.refresh()

    def wait_for_garlic(self):
        return self.queue_opt.get() and not self.transfer_queue.ready

    def submit(self,request,*,queueable=True):
        if request.mode in SHUTTLE_MODES and self.runtime_missing:
            return
        if (self.busy or self.monitoring or self.transfer_queue.pending
                or (request.mode in SHUTTLE_MODES and self.shuttle_busy)):
            return
        if not queueable or not self.wait_for_garlic():
            self.start_request(request)
            return
        if not self.transfer_queue.enqueue(request):
            return
        self.show_queue_status(f"Queued · {request.label} · This window must stay open.")
        self.refresh()
        self.probe_garlic()
        if request.inputs is None:
            return

        def capture():
            try:
                snapshot=request.inputs()
                self.events.put(("queue_inputs",(request,snapshot,True)))
            except (Exception,SystemExit):
                self.events.put(("queue_inputs",(request,None,False)))

        threading.Thread(target=capture,daemon=True).start()

    def dispatch_queue(self):
        if not self.transfer_queue.pending or self.root.grab_current():
            return
        idle=not (self.busy or self.monitoring or self.summary_pending or self.shuttle_busy)
        claimed=self.transfer_queue.take(idle=idle)
        if claimed is None:
            return
        request,snapshot=claimed
        self.schedule_garlic()
        self.queued_run=request.label
        self.show_queue_status(f"Starting · {request.label}")
        self.start_request(request,snapshot)

    def start_request(self,request,snapshot=None):
        if request.mode in SHUTTLE_MODES and self.runtime_missing:
            return
        if request.mode in ("quick-retry","quick-open"):
            self.handshake.reset()
            self.console_power_prompt=False
        expected_retry_stamp=self.summary.get("pending_stamp") if request.mode=="quick-retry" else None
        if request.mode in INBOX_COMPLETION_MODES:
            self.pending_slot_picker=None
        if request.mode in TRANSFER_MODES:
            self.console_download_stopped=False
            if request.mode=="quick-download":
                self.download_users={}
                self.download_picker=None
                self.download_from.set("")
                self.download_from_box.configure(values=(),state="disabled")
                self.handshake.reset()
                self.transfer_line.configure(text="Preparing download. No transfer confirmed yet.")
            else:
                self.handshake.start()
            self.transfer_cancel_note.grid_remove()
        def operate(progress):
            if snapshot is not None:
                try:
                    current=request.inputs()
                except (Exception,SystemExit) as exc:
                    raise b.Blocked("The queued files could not be verified. Review them before starting.") from exc
                b.require(current==snapshot,"The queued selection changed. Review it before starting.")
            if request.mode in TRANSFER_MODES and request.mode!="single-send":
                from shuttle_control import preflight
                preflight(progress)
            if request.mode in INBOX_COMPLETION_MODES:
                return self.track_completed_inbox(request,progress,snapshot,expected_retry_stamp)
            return request.run(progress,snapshot)

        if request.mode.startswith("quick-"):
            self.home_info.configure(text="Opening selected saves…" if request.mode=="quick-open" else "Starting…")
            self.home_progress.pack(fill="x")
            self.home_progress.start(12)
        elif request.mode=="moses-send":
            self.moses_info.configure(text="Starting…")
            self.moses_progress.pack(fill="x")
            self.moses_progress.start(12)
        elif request.mode.startswith("single-"):
            message={"single-load":"Reading the local session…","single-prepare":"Preparing the selected save…",
                     "single-send":"Starting the confirmed send…"}[request.mode]
            self.single_info.configure(text=message)
            self.single_progress.pack(fill="x")
            self.single_progress.start(12)
        self.run(operate,request.mode)

    @staticmethod
    def track_completed_inbox(request,progress,snapshot,expected_retry_stamp):
        import quick
        try:
            previous_stamp=quick._inbox().name
        except (Exception,SystemExit):
            previous_stamp=None
        confirmed_owner=None

        def watch(message):
            nonlocal confirmed_owner
            if isinstance(message,tuple) and message and message[0]=="download_selected":
                confirmed_owner=message[1]["id"]
            progress(message)

        message=request.run(watch,snapshot)
        try:
            folder=quick._inbox()
            scope,_,_=quick._inbox_profile(folder)
            verified=(folder.name==expected_retry_stamp if request.mode=="quick-retry" else
                      folder.name!=previous_stamp and scope[2]==confirmed_owner)
            return InboxCompletion(message,(folder.name,scope) if verified else None)
        except (Exception,SystemExit):
            return InboxCompletion(message,None)

    def build_home(self):
        header=ttk.Frame(self.home)
        header.pack(fill="x",pady=(0,6))
        ttk.Label(header,text="Whiteshark PS5",font=("Segoe UI",21,"bold"),foreground="#52e1cf").pack(side="left")
        ttk.Button(header,text="About",command=self.show_about).pack(side="right",padx=(8,0))
        if self.developer_mode:
            self.open_workspace=ttk.Button(header,text="Animal testing",command=self.show_workspace)
            self.open_workspace.pack(side="right")
            self.open_moses=ttk.Button(header,text="Load Moses",style="Go.TButton",command=self.show_moses)
            self.open_moses.pack(side="right",padx=(0,8))
        self.open_single_button=ttk.Button(header,text="Upload",command=self.show_single)
        self.open_single_button.pack(side="right",padx=(0,8))
        ttk.Button(header,text="Setup",command=self.show_setup).pack(side="right",padx=(0,8))
        actions=[("download","Download from PS5","Saves a local copy. Choose which slots to open after download.")]
        if self.developer_mode:
            actions.append(("send","Send prepared 15","Sends SARC0000 through SARC0014 in one session and can replace newer PS5 progress."))
        self.home_buttons={}
        self.home_details={}
        for action,title,help_text in actions:
            card=ttk.Frame(self.home,style="Card.TFrame",padding=(12,6))
            card.pack(fill="x",pady=(0,5))
            bar=ttk.Frame(card,style="Card.TFrame")
            bar.pack(fill="x")
            button=ttk.Button(bar,text=title,style="Go.TButton",command=lambda action=action:self.quick_action(action))
            button.pack(side="left")
            self.home_buttons[action]=button
            if action=="download":
                ttk.Button(bar,text="My saves",command=self.show_history).pack(side="right")
                if self.developer_mode:
                    keep=ttk.Button(bar,text="Keep as Moses",command=lambda:self.quick_action("keep"))
                    keep.pack(side="left",padx=8)
                    self.home_buttons["keep"]=keep
                self.home_buttons["retry"]=ttk.Button(bar,text="Retry decryption",style="Go.TButton",
                                                     command=lambda:self.quick_action("retry"))
                self.home_buttons["open"]=ttk.Button(bar,text="Open save slots…",command=self.show_slot_picker)
            if action=="download":
                from_bar=ttk.Frame(card,style="Card.TFrame")
                from_bar.pack(fill="x",pady=(4,0))
                ttk.Label(from_bar,text="From",style="Card.TLabel").pack(side="left",padx=(0,9))
                self.download_from=tk.StringVar(master=self.root,value="")
                self.download_from_box=ttk.Combobox(from_bar,textvariable=self.download_from,state="disabled",width=24)
                self.download_from_box.pack(side="left")
                self.download_from_box.bind("<<ComboboxSelected>>",lambda event:self.refresh_download_profile_controls())
                self.download_switch=tk.BooleanVar(master=self.root,value=True)
                self.download_switch_box=ttk.Checkbutton(from_bar,text="Switch user",variable=self.download_switch)
                self.download_switch_box.pack(side="left",padx=(8,0))
                self.download_continue=ttk.Button(from_bar,text="Continue",command=self.choose_download_from,
                                                  state="disabled")
                self.download_continue.pack(side="left",padx=(8,0))
            summary=ttk.Frame(card,style="Card.TFrame")
            summary.pack(fill="x",pady=(4,0))
            detail=ttk.Label(summary,text="Checking local files…",style="Card.TLabel",font=("Segoe UI",10,"bold"))
            detail.pack(side="left")
            self.home_details[action]=detail
            if action=="download":
                self.slot_summary=ttk.Label(summary,style="Card.TLabel",foreground="#bccfe7")
                self.slot_summary.pack(side="right")
            ttk.Label(card,text=help_text,wraplength=550,style="Card.TLabel",foreground="#bccfe7").pack(anchor="w")
        area,self.home_info=self.reserved_label(self.home,foreground="#87eae1")
        area.pack(fill="x",pady=(4,5))
        self.home_progress=self.reserve_progress(self.home)

    def show_about(self):
        messagebox.showinfo(
            "About Whiteshark Shuttle",
            "Based on Save Garage by NotHGM\nhttps://github.com/NotHGM/save-garage\n\n"
            "This is a modified version of Save Garage. NotHGM does not make, check or support this tool.",
            parent=self.root,
        )

    def build_history(self):
        header=ttk.Frame(self.history)
        header.pack(fill="x",pady=(0,5))
        ttk.Label(header,text="My saves",font=("Segoe UI",21,"bold"),foreground="#52e1cf").pack(side="left")
        ttk.Button(header,text="Back",command=self.show_home).pack(side="right")
        ttk.Button(header,text="Refresh",command=self.refresh_history).pack(side="right",padx=(0,8))
        ttk.Button(header,text="Save library",command=self.open_save_library).pack(side="right",padx=(0,8))
        ttk.Button(header,text="Profile backups",command=self.open_profile_backups).pack(side="right",padx=(0,8))
        ttk.Label(self.history,text="Select a ready save to copy it to a folder or keep it in your library.",
                  foreground="#bccfe7").pack(anchor="w",pady=(0,8))
        actions=ttk.Frame(self.history)
        actions.pack(side="bottom",fill="x",pady=(5,0))
        self.history_add=ttk.Button(actions,text="Add to library",style="Go.TButton",
                                    command=self.add_history_save_to_library,state="disabled")
        self.history_add.pack(side="right")
        self.history_copy=ttk.Button(actions,text="Copy to…",command=self.copy_history_save,state="disabled")
        self.history_copy.pack(side="right",padx=(0,8))
        self.history_backup=ttk.Button(actions,text="Replace profile backup",command=self.replace_profile_backup,
                                       state="disabled")
        self.history_backup.pack(side="right",padx=(0,8))
        area,self.history_status=self.reserved_label(actions,lines=1,foreground="#87eae1")
        area.pack(side="left",fill="x",expand=True,padx=(0,8))
        tables=ttk.Frame(self.history)
        tables.pack(fill="both",expand=True)
        tables.columnconfigure(0,weight=1)
        tables.columnconfigure(1,weight=2)
        tables.rowconfigure(0,weight=1)
        self.history_sessions=self.history_table(
            tables,0,(("When",116,False),("Session owner",150,True),("Slots",42,False)))
        self.history_slots=self.history_table(
            tables,1,(("Save",166,False),("In-game title",125,True),("Local copy",79,False),("Comparison",89,False)))
        self.history_sessions.bind("<<TreeviewSelect>>",lambda event:self.compare_history_selection())
        self.history_slots.bind("<<TreeviewSelect>>",lambda event:self.refresh_history_library_button())

    @staticmethod
    def history_table(parent,index,columns):
        frame=ttk.Frame(parent,style="Card.TFrame")
        frame.grid(row=0,column=index,sticky="nsew",padx=(0,8) if index==0 else 0)
        names=[column[0] for column in columns]
        tree=ttk.Treeview(frame,columns=names,show="headings",style="Moses.Treeview",selectmode="browse",height=5)
        scrollbar=ttk.Scrollbar(frame,command=tree.yview)
        scrollbar.pack(side="right",fill="y")
        tree.pack(side="left",fill="both",expand=True)
        tree.configure(yscrollcommand=scrollbar.set)
        for column,width,stretch in columns:
            tree.heading(column,text=column,anchor="w")
            tree.column(column,width=width,minwidth=min(width,90),stretch=stretch)
        return tree

    def show_history(self):
        if self.busy or self.monitoring:
            return
        self.view="history"
        for frame in (self.home,self.moses,self.single,self.workspace):
            frame.pack_forget()
        self.history.pack(fill="both",expand=True)
        self.root.title("Whiteshark   /   PS5   /   My saves")
        self.refresh_history()

    def refresh_history(self):
        self.history_cancel.set()
        self.history_compare_cancel.set()
        self.history_request+=1
        self.history_cancel=cancel=threading.Event()
        request=self.history_request
        self.history_records={}
        self.history_displayed_record=None
        self.history_sessions.delete(*self.history_sessions.get_children())
        self.history_slots.delete(*self.history_slots.get_children())
        self.refresh_history_library_button()
        self.history_status.configure(text="Reading local downloads…")

        def read():
            backup_problem=False
            try:
                from save_history import read_history
                records=read_history(cancel)
            except (Exception,SystemExit):
                records=None
            if records and not cancel.is_set():
                backup_problem=profile_backups.seed_backups(records,cancel)
            if not cancel.is_set():
                self.events.put(("history_loaded",(request,records,backup_problem)))

        threading.Thread(target=read,daemon=True).start()

    def show_history_rows(self,request,records,backup_problem=False):
        if self.view!="history" or request!=self.history_request:
            return
        if records is None:
            self.history_status.configure(text="Local downloads could not be read. Check the Shuttle data folder and refresh.")
            return
        if not records:
            self.history_status.configure(text="No local downloads found.")
            return
        for index,record in enumerate(records):
            item=str(index)
            self.history_records[item]=record
            self.history_sessions.insert("","end",iid=item,values=(
                record.date.strftime("%d %b %Y %H:%M"),record.owner,len(record.slots) if record.slots is not None else "Unknown"))
        if backup_problem:
            messagebox.showwarning("Profile backups","Some original manual saves could not be verified for backup.",
                                   parent=self.root)
        self.history_sessions.selection_set("0")
        self.history_sessions.focus("0")

    def compare_history_selection(self):
        if self.view!="history":
            return
        self.history_compare_cancel.set()
        self.history_compare_request+=1
        self.history_displayed_record=None
        self.history_slots.delete(*self.history_slots.get_children())
        self.refresh_history_library_button()
        items=self.history_sessions.selection()
        record=self.history_records.get(items[0]) if items else None
        if record is None:
            return
        if record.slots is None:
            self.history_status.configure(text="The local owner or playable save list could not be verified for this download.")
            return
        self.history_status.configure(text="Comparing local save files…")
        request=self.history_compare_request
        self.history_compare_cancel=cancel=threading.Event()

        def compare():
            try:
                from save_history import compare_slots
                rows=compare_slots(record,cancel)
            except (Exception,SystemExit):
                rows=None
            if not cancel.is_set():
                self.events.put(("history_compared",(request,rows,record)))

        threading.Thread(target=compare,daemon=True).start()

    def show_history_comparison(self,request,rows,record):
        if self.view!="history" or request!=self.history_compare_request:
            return
        if rows is None:
            self.history_status.configure(text="The local files could not be compared.")
            return
        self.history_displayed_record=record
        for index,row in enumerate(rows):
            self.history_slots.insert("","end",iid=str(index),values=row)
        if record.previous is None:
            self.history_status.configure(text="No verified previous local download for comparison.")
        else:
            date=record.previous.date.strftime("%d %b %Y %H:%M")
            self.history_status.configure(text="Previous download for this profile · "+date)

    def refresh_history_library_button(self):
        selection=self.history_slots.selection()
        ready=bool(selection and self.history_slots.set(selection[0],"Local copy")=="Ready")
        self.history_add.configure(state="normal" if ready else "disabled")
        self.history_copy.configure(state="normal" if ready else "disabled")
        record,slot=self.selected_backup_slot()
        can_replace=bool(slot and profile_backups.has_backup(record))
        self.history_backup.configure(state="normal" if can_replace else "disabled")

    def selected_backup_slot(self):
        sessions=self.history_sessions.selection()
        slots=self.history_slots.selection()
        record=self.history_records.get(sessions[0]) if sessions else None
        if record and record is self.history_displayed_record and record.slots and slots:
            slot=record.slots[int(slots[0])]
            if profile_backups.MANUAL.fullmatch(slot):
                return record,slot
        return None,None

    def replace_profile_backup(self):
        record,slot=self.selected_backup_slot()
        if not record or not profile_backups.has_backup(record):
            return
        manual=f"Manual {int(slot[-4:])+1}"
        date=record.date.strftime("%d %b %Y %H:%M")
        if not messagebox.askyesno("Replace profile backup",
                                   f"Replace the local backup for {record.owner} with {manual} from {date}?",
                                   parent=self.root):
            return
        try:
            profile_backups.keep_backup(record,slot,replace=True)
        except (profile_backups.BackupError,OSError) as exc:
            messagebox.showerror("Could not replace profile backup",str(exc),parent=self.root)
        else:
            self.history_status.configure(text=f"Replaced profile backup · {record.owner} · {manual}")

    def open_profile_backups(self):
        try:
            entries,unreadable=profile_backups.list_backups()
        except (profile_backups.BackupError,OSError) as exc:
            messagebox.showerror("Could not read profile backups",str(exc),parent=self.root)
            return
        window=tk.Toplevel(self.root)
        window.title("Profile backups")
        window.transient(self.root)
        panel=ttk.Frame(window,padding=12)
        panel.pack(fill="both",expand=True)
        panel.columnconfigure(0,weight=1)
        panel.rowconfigure(0,weight=1)
        table=self.history_table(panel,0,(("Profile",185,True),("Downloaded",150,False),("Save",95,False)))
        for entry in entries:
            table.insert("","end",values=(entry.owner,entry.date.strftime("%d %b %Y %H:%M"),entry.label))
        if unreadable or not entries:
            text=f"Unreadable backups · {unreadable}" if unreadable else "No profile backups saved yet."
            ttk.Label(panel,text=text).grid(row=1,column=0,sticky="w",pady=(8,0))
        ttk.Button(panel,text="Close",command=window.destroy).grid(row=2,column=0,sticky="e",pady=(8,0))

    def selected_history_save(self):
        from save_history import opened_slot_file

        sessions=self.history_sessions.selection()
        selected=self.history_slots.selection()
        if not sessions or not selected:
            return
        record=self.history_records.get(sessions[0])
        file=opened_slot_file(record,int(selected[0])) if record is self.history_displayed_record and record else None
        if file is None:
            self.history_status.configure(text="Open this save locally before copying it.")
            return
        return record,file

    def copy_history_save(self):
        from save_history import export_copy
        choice=self.selected_history_save()
        if not choice:
            return
        record,file=choice
        target=filedialog.asksaveasfilename(parent=self.root,title="Copy save to…",
                                            initialfile=file.name,confirmoverwrite=True)
        if not target:
            return
        try:
            export_copy(file,Path(target),record.folder)
        except (OSError,ValueError) as exc:
            messagebox.showerror("Could not copy save",str(exc),parent=self.root)
        else:
            self.history_status.configure(text=f"Copied · {target}")

    def add_history_save_to_library(self):
        choice=self.selected_history_save()
        if not choice:
            return
        record,file=choice
        selected=self.history_slots.selection()
        try:
            entry,added=save_archive.add_save(file,owner=record.owner,session=record.folder.name,
                                            slot=self.history_slots.set(selected[0],"Save"))
        except preview.PreviewError as exc:
            self.history_status.configure(text=str(exc))
        except OSError:
            self.history_status.configure(text="The save library could not store this copy.")
        else:
            name=entry.mission or entry.file.name
            action="Added to library" if added else "Already in library"
            self.history_status.configure(text=f"{action} · {name}")

    def open_save_library(self, choose=None):
        window=tk.Toplevel(self.root)
        window.withdraw()
        window.title("Save library")
        window.transient(self.root)
        window.geometry("900x440")
        window.resizable(False,False)
        body=ttk.Frame(window,padding=16)
        body.pack(fill="both",expand=True)
        body.columnconfigure(0,weight=1)
        body.rowconfigure(2,weight=1)
        ttk.Label(body,text="Save library",font=("Segoe UI",18,"bold"),
                  foreground="#52e1cf").grid(row=0,column=0,sticky="w")
        filters=ttk.Frame(body)
        filters.grid(row=1,column=0,sticky="ew",pady=(5,8))
        query=tk.StringVar(master=window)
        ttk.Label(filters,text="Search saves").pack(side="left",padx=(0,8))
        search=ttk.Entry(filters,textvariable=query)
        search.pack(side="left",fill="x",expand=True,padx=(0,12))
        source=tk.StringVar(master=window,value="All sources")
        ttk.Label(filters,text="Source").pack(side="left",padx=(0,6))
        sources=ttk.Combobox(filters,textvariable=source,state="readonly",width=15)
        sources.pack(side="left",padx=(0,10))
        favorites=tk.BooleanVar(master=window)
        ttk.Checkbutton(filters,text="Favourites only",variable=favorites).pack(side="left")
        table=ttk.Frame(body)
        table.grid(row=2,column=0,sticky="nsew")
        table.columnconfigure(0,weight=1)
        table.rowconfigure(0,weight=1)
        columns=(("★",30),("Label",182),("Mission",149),("Saved",144),("Owner",112),
                 ("Source slot",100),("Source",105))
        tree=self.history_table(table,0,tuple((key,width,key=="Label") for key,width in columns))
        actions=ttk.Frame(body)
        actions.grid(row=3,column=0,sticky="ew",pady=(8,0))
        ttk.Button(actions,text="Close",command=window.destroy).pack(side="right")
        status=ttk.Label(actions,foreground="#87eae1")
        status.pack(side="left")
        entries=[]
        load_error=False
        try:
            entries=save_archive.list_saves()
        except OSError:
            load_error=True
        sources.configure(values=("All sources",*sorted({entry.source_name for entry in entries})))
        matches=[]

        def selected_save():
            selection=tree.selection()
            return matches[int(selection[0])] if selection else None

        def use_save(event=None):
            entry=selected_save()
            if entry is None or choose is None:
                return
            try:
                file=save_archive.checked_file(entry)
            except (OSError,preview.PreviewError):
                status.configure(text="This library copy is unavailable or has changed.")
                return
            window.destroy()
            choose(entry,file)

        if choose is not None:
            use=ttk.Button(actions,text="Use selected save",command=use_save,style="Go.TButton",state="disabled")
            use.pack(side="right",padx=(0,8))
            tree.bind("<Double-1>",use_save)
            tree.bind("<Return>",use_save)

        def update_entry(entry, **changes):
            try:
                updated=save_archive.update_preferences(entry,**changes)
            except (OSError,ValueError):
                status.configure(text="Couldn't update this library entry.")
                return
            entries[entries.index(entry)]=updated
            filter_saves(keep_digest=updated.digest)

        def toggle_favorite():
            entry=selected_save()
            if entry is not None:
                update_entry(entry,favorite=not entry.favorite)

        def rename_save():
            entry=selected_save()
            if entry is None:
                return
            from tkinter import simpledialog
            label=simpledialog.askstring("Edit label","Save label",initialvalue=entry.label,parent=window)
            if label is not None:
                update_entry(entry,label=label)

        favorite=ttk.Button(actions,text="Add favourite",command=toggle_favorite,state="disabled")
        favorite.pack(side="right",padx=(0,8))
        rename=ttk.Button(actions,text="Edit label",command=rename_save,state="disabled")
        rename.pack(side="right",padx=(0,8))

        def update_actions(event=None):
            entry=selected_save()
            state="normal" if entry else "disabled"
            favorite.configure(state=state,text="Remove favourite" if entry and entry.favorite else "Add favourite")
            rename.configure(state=state)
            if choose is not None:
                use.configure(state=state)

        def filter_saves(*args,keep_digest=None):
            selection=selected_save()
            if keep_digest is None and selection is not None:
                keep_digest=selection.digest
            tree.delete(*tree.get_children())
            chosen_source=None if source.get()=="All sources" else source.get()
            matches[:]=save_archive.search_saves(entries,query.get(),source=chosen_source,favorites_only=favorites.get())
            for index,entry in enumerate(matches):
                tree.insert("","end",iid=str(index),values=(
                    "★" if entry.favorite else "",entry.label or "—",entry.mission or entry.file.name,
                    self.slot_saved_text(entry.saved_at) or "Unavailable",entry.owner or "—",
                    entry.slot or entry.file.name,entry.source_name))
                if entry.digest==keep_digest:
                    tree.selection_set(str(index))
                    tree.see(str(index))
            if load_error:
                message="The local save library could not be read."
            elif not entries:
                message="In My saves, select a ready save and click Add to library."
            else:
                message=f"{len(matches)} of {len(entries)} saves" if matches else "No saves match your search."
            status.configure(text=message)
            update_actions()

        tree.bind("<<TreeviewSelect>>",update_actions)
        query.trace_add("write",filter_saves)
        source.trace_add("write",filter_saves)
        favorites.trace_add("write",filter_saves)
        filter_saves()
        window.bind("<Escape>",lambda event:window.destroy())
        window.deiconify()
        window.grab_set()
        search.focus_set()

    def show_setup(self):
        if self.setup_window is not None:
            self.setup_window.lift()
            return
        window=tk.Toplevel(self.root)
        self.setup_window=window
        window.title("Whiteshark Shuttle Setup")
        window.transient(self.root)
        window.configure(bg="#101927")
        window.resizable(False,False)
        window.protocol("WM_DELETE_WINDOW",self.close_setup)
        window.bind("<Escape>",lambda event:self.close_setup())
        body=ttk.Frame(window,padding=16)
        body.pack(fill="both",expand=True)
        ttk.Label(body,text="Connection setup",font=("Segoe UI",15,"bold"),
                  foreground="#52e1cf").pack(anchor="w",pady=(0,8))
        self.setup_status={}
        for key in ("service","account","priority","pairing"):
            label=ttk.Label(body,wraplength=390)
            label.pack(anchor="w",pady=(0,3))
            self.setup_status[key]=label
        area,self.setup_detail=self.reserved_label(body)
        area.configure(width=390)
        area.pack(fill="x",pady=(6,8))
        actions=ttk.Frame(body)
        actions.pack(fill="x")
        self.setup_refresh_button=ttk.Button(actions,text="Refresh connection",command=self.refresh_setup_connection)
        self.setup_refresh_button.pack(side="left")
        self.setup_sign_in_button=ttk.Button(actions,text="Sign in",command=self.setup_sign_in)
        self.setup_sign_in_button.pack(side="left",padx=(6,0))
        self.setup_pair_button=ttk.Button(actions,text="Pair PS5",width=15,command=self.setup_pair)
        self.setup_pair_button.pack(side="left",padx=(6,0))
        ttk.Button(actions,text="Close",command=self.close_setup).pack(side="right",padx=(6,0))
        self.refresh_setup()
        window.update_idletasks()
        width=window.winfo_reqwidth()+2
        x=min(self.root.winfo_rootx()+18,window.winfo_screenwidth()-width-12)
        y=self.root.winfo_rooty()+18
        window.geometry(f"{width}x{window.winfo_reqheight()+2}+{max(0,x)}+{max(0,y)}")

    def close_setup(self):
        if self.setup_window is not None:
            self.setup_window.destroy()
            self.setup_window=None

    def setup_idle(self):
        return not (self.busy or self.monitoring or self.shuttle_busy or self.transfer_queue.pending)

    def setup_account_idle(self):
        return not (self.garlic_login_running or self.garlic_login_reading
                    or self.runtime_missing)

    def setup_can_pair(self):
        observation=self.console_observation
        return (self.setup_idle() and self.setup_account_idle() and self.account_evidence is not None
                and self.account_check_current
                and observation is not None and observation.state=="needs_pairing"
                and self.transfer_queue.state=="online")

    def setup_pair_button_label(self):
        if self.pairing_running or self.setup_refreshing:
            return "Checking…"
        observation=self.console_observation
        if observation is not None:
            if observation.state=="offline":
                return "Offline"
            if observation.state=="paired":
                return "Paired ✓"
            if observation.state=="saved":
                return "Pairing saved ✓"
        return "Pair PS5"

    def refresh_setup(self):
        if self.setup_window is None:
            return
        for key,source in (("service",self.garlic_label),("account",self.garlic_login),
                           ("priority",self.transfer_priority),("pairing",self.pairing_status)):
            self.setup_status[key].configure(text=source.cget("text"),foreground=source.cget("foreground"))
        observed_note=self.console_observation.note if self.console_observation is not None else ""
        detail=observed_note or self.garlic_account_detail.cget("text") or self.setup_pairing_note or self.garlic_detail.cget("text")
        if self.garlic_login_reading:
            detail="Checking your existing Garlic authorization…"
        if self.console_pair_prompt:
            detail=connection.PAIR_WAIT
        self.setup_detail.configure(text=detail)
        ready=self.setup_idle()
        account_idle=self.setup_account_idle()
        self.setup_refresh_button.configure(state="normal" if ready and not (self.health_probe_running
                    or self.garlic_login_running or self.garlic_login_reading) else "disabled")
        self.setup_sign_in_button.configure(state="normal" if ready and account_idle and self.setup_can_sign_in else "disabled")
        self.setup_pair_button.configure(text=self.setup_pair_button_label(),
                                         state="normal" if self.setup_can_pair() else "disabled")

    def refresh_setup_connection(self):
        if not self.setup_idle() or (self.health_probe_running or self.garlic_login_running
                                    or self.garlic_login_reading):
            return
        self.probe_garlic()
        self.schedule_transfer_status(immediate=True)
        self.setup_refreshing=True
        if self.garlic_login_timer is not None:
            self.root.after_cancel(self.garlic_login_timer)
            self.garlic_login_timer=None
        self.read_garlic_login(passive=True)
        self.refresh_setup()

    def setup_sign_in(self):
        if self.setup_can_sign_in and self.setup_idle() and self.setup_account_idle():
            self.start_garlic_login(manual=True)
            self.refresh_setup()

    def setup_pair(self):
        if self.setup_can_pair():
            self.start_home_pairing(retry=True)
            self.refresh_setup()

    @staticmethod
    def slot_label(name):
        if name==AUTOSAVE:
            return "Autosave · memory.dat"
        if not isinstance(name,str) or not name.startswith(b.PREFIX):
            return None
        slot=name.removeprefix(b.PREFIX)
        digits=slot.removeprefix("SARC")
        if slot.startswith("SARC") and len(digits)==4 and digits.isascii() and digits.isdecimal():
            return f"Manual save {int(digits)+1} · {slot}"
        return None

    def open_slot_label(self,name):
        if name==AUTOSAVE:
            return "Autosave"
        if not isinstance(name,str) or not name.startswith(b.PREFIX):
            return None
        slot=name.removeprefix(b.PREFIX)
        digits=slot.removeprefix("SARC")
        if slot.startswith("SARC") and len(digits)==4 and digits.isascii() and digits.isdecimal():
            return f"Manual save {int(digits)+1}"
        return None

    @staticmethod
    def slot_saved_text(value):
        if not isinstance(value,str) or not value:
            return ""
        try:
            stamp=datetime.fromisoformat(value.replace("Z","+00:00")).astimezone()
        except ValueError:
            return ""
        return stamp.strftime("%d %b %Y, %H:%M")

    def slot_title_text(self,name):
        return (self.summary.get("slot_titles") or {}).get(name) or ""

    def slot_time_text(self,name):
        return self.slot_saved_text((self.summary.get("slot_times") or {}).get(name))

    def slot_offer(self):
        stamp=self.summary.get("session_stamp")
        raw=self.summary.get("available_slots")
        if not isinstance(stamp,str) or not stamp or not isinstance(raw,list) or not self.summary.get("session_scope"):
            return None,()
        files=tuple(dict.fromkeys(name for name in raw if self.open_slot_label(name)))
        return stamp,tuple(sorted(files,key=lambda name:(name==AUTOSAVE,name)))

    def slot_offer_identity(self):
        stamp,files=self.slot_offer()
        return stamp,files,self.summary.get("session_scope"),self.summary.get("session_selection")

    def ready_open_slots(self,files):
        ready=self.summary.get("ready_slots")
        return {name for name in files if isinstance(ready,list) and name in ready}

    def can_open_slots(self):
        return (self.view=="home" and not self.busy and not self.monitoring and not self.shuttle_busy
                and not self.summary_pending and not self.transfer_queue.pending)

    def update_slot_summary(self):
        stamp,files=self.slot_offer()
        for key,visible in (("open",bool(files)),("retry",bool(self.summary.get("can_retry") and not files))):
            button=self.home_buttons[key]
            if visible:
                button.pack(side="left")
            else:
                button.pack_forget()
        ready=self.ready_open_slots(files)
        self.slot_summary.configure(text=f"{len(ready)} ready · {len(files)-len(ready)} need opening" if files else "")
        if self.slot_dialog:
            if self.slot_offer_identity()!=self.slot_dialog_offer:
                self.close_slot_picker(save=False)
                self.home_info.configure(text="The download changed. Choose slots from the latest session.")
            else:
                for name,label in self.slot_states.items():
                    label.configure(text="Ready" if name in ready else "Needs opening",
                                    foreground="#71efba" if name in ready else "#ffce80")
                    title=self.slot_titles.get(name)
                    saved=self.slot_times.get(name)
                    if title:
                        title.configure(text=self.slot_title_text(name))
                    if saved:
                        saved.configure(text=self.slot_time_text(name))
        preferred=self.summary.get("preferred_download")
        if not self.busy:
            label=preferred["name"] if preferred else ""
            self.download_from.set(label)
            self.download_from_box.configure(values=(label,) if label else ())
            if not self.download_preference_loaded:
                self.download_switch.set(preferred is None)
                self.download_preference_loaded=True
    def maybe_show_slot_picker(self):
        if self.pending_slot_picker is None or self.summary_pending:
            return
        stamp,files,scope,_=self.slot_offer_identity()
        if self.pending_slot_picker!=(stamp,scope) or not files:
            self.pending_slot_picker=None
            return
        if self.slot_dialog:
            if self.slot_dialog_offer==self.slot_offer_identity():
                self.pending_slot_picker=None
            return
        if (self.transfer_status_epoch==self.transfer_epoch and self.can_open_slots()
                and self.root.grab_current() is None):
            self.show_slot_picker()

    def refresh_slot_picker(self):
        if self.slot_dialog:
            allowed=self.can_open_slots() and self.slot_offer_identity()==self.slot_dialog_offer
            for check in self.slot_inputs:
                check.configure(state="normal" if allowed else "disabled")
            chosen=any(var.get() for var in self.slot_checks.values())
            self.slot_popup_open.configure(state="normal" if allowed and chosen else "disabled")

    def remember_slot_checks(self):
        if not self.can_open_slots() or self.slot_offer_identity()!=self.slot_dialog_offer:
            self.home_info.configure(text="The download changed. Choose slots from the latest session.")
            return False
        chosen=tuple(name for name,var in self.slot_checks.items() if var.get())
        import quick
        stamp,_,scope,_=self.slot_dialog_offer
        try:
            quick.verify_inbox_profile(stamp,scope)
            if set(chosen)!=self.slot_initial_checks:
                quick.remember_slots(chosen,expected_stamp=stamp,expected_scope=scope)
                self.summary["remembered_slots"]=list(chosen)
        except (Exception,SystemExit):
            self.home_info.configure(text="Slot selection could not be saved. Reopen the current download and try again.")
            return False
        return True

    def refresh_download_profile_controls(self):
        waiting=self.download_picker is not None and self.busy and self.mode=="quick-download"
        self.download_from_box.configure(state="readonly" if waiting else "disabled")
        self.download_continue.configure(state="normal" if waiting and self.download_from.get() in self.download_users else "disabled")
        self.download_switch_box.configure(state="disabled" if self.busy or self.monitoring or self.shuttle_busy
                                          or self.transfer_queue.pending else "normal")

    def choose_download_from(self):
        label=self.download_from.get()
        account=self.download_users.get(label)
        if not account or not self.busy or self.mode!="quick-download" or self.download_picker is None:
            return
        if self.download_picker.confirm(account):
            self.download_picker=None
            self.refresh_download_profile_controls()
            self.refresh_console_instructions()
            self.home_info.configure(text="Confirming "+label+"…")

    @staticmethod
    def label_download_accounts(users):
        mapping={}
        names=[user["name"].casefold() for user in users]
        reserved=set(names)
        counters={}
        for user in sorted(users,key=lambda item:(item["name"].casefold(),item["id"])):
            label=user["name"]
            key=label.casefold()
            if names.count(key)>1:
                number=counters.get(key,0)+1
                while True:
                    label=f"{user['name']} ({number})"
                    if label.casefold() not in reserved:
                        break
                    number+=1
                counters[key]=number
                reserved.add(label.casefold())
            mapping[label]=user
        return mapping

    def show_download_accounts(self,accounts,picker,preferred_missing):
        if not self.busy or self.mode!="quick-download":
            return
        self.download_users=self.label_download_accounts(accounts)
        self.download_picker=picker
        self.download_from.set("")
        self.download_switch.set(True)
        self.download_from_box.configure(values=tuple(self.download_users))
        self.refresh_download_profile_controls()
        message="Choose a PS5 profile, then click Continue."
        if preferred_missing:
            message="Saved profile unavailable. Choose a PS5 profile, then click Continue."
        self.home_info.configure(text=message)
        self.refresh_console_instructions()
        self.root.after_idle(self.open_profile_list,picker)

    def open_profile_list(self,picker):
        # Post once for this list. Respect Escape and never reopen after confirmation.
        box=self.download_from_box
        if (self.download_picker is not picker or not self.busy or self.mode!="quick-download"
                or not self.download_users or self.download_from.get() or not box.winfo_viewable()):
            return
        box.focus_set()
        box.event_generate("<Down>")

    def show_slot_picker(self):
        stamp,files=self.slot_offer()
        if not files or not self.can_open_slots():
            return
        if self.slot_dialog:
            self.slot_dialog.lift()
            self.consume_slot_picker_offer()
            return
        popup=tk.Toplevel(self.root)
        self.slot_dialog=popup
        self.slot_dialog_offer=self.slot_offer_identity()
        popup.withdraw()
        popup.title("Open save slots")
        popup.configure(bg="#101927")
        popup.transient(self.root)
        popup.protocol("WM_DELETE_WINDOW",self.close_slot_picker)
        popup.bind("<Escape>",lambda event:self.close_slot_picker())
        panel=ttk.Frame(popup,padding=14)
        panel.pack(fill="both",expand=True)
        ttk.Label(panel,text="Choose saves to open locally",font=("Segoe UI",13,"bold")).pack(anchor="w")
        profile=self.summary.get("session_owner") or "PS5 user"
        preference=self.summary.get("preferred_download")
        next_profile=preference["name"] if preference else "Choose on next download"
        if preference and self.download_switch.get():
            next_profile+=" · Switch user selected"
        ttk.Label(panel,text=f"Downloaded session · {stamp}",foreground="#bccfe7").pack(anchor="w")
        ttk.Label(panel,text=f"Session owner · {profile}",foreground="#edf5ff",wraplength=620).pack(anchor="w")
        ttk.Label(panel,text=f"Preferred next download · {next_profile}",foreground="#bccfe7",
                  wraplength=620).pack(anchor="w",pady=(0,8))
        list_panel=ttk.Frame(panel,style="Card.TFrame")
        list_panel.pack(fill="both",expand=True)
        canvas=tk.Canvas(list_panel,height=min(280,28*(len(files)+1)),width=620,background="#182638",highlightthickness=0)
        scrollbar=ttk.Scrollbar(list_panel,command=canvas.yview)
        scrollbar.pack(side="right",fill="y")
        canvas.pack(side="left",fill="both",expand=True)
        canvas.configure(yscrollcommand=scrollbar.set)
        rows=ttk.Frame(canvas,style="Card.TFrame",padding=(6,2))
        inner=canvas.create_window(0,0,anchor="nw",window=rows)
        rows.columnconfigure(1,weight=1)
        rows.bind("<Configure>",lambda event:canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",lambda event:canvas.itemconfigure(inner,width=event.width))
        popup.bind("<MouseWheel>",lambda event:canvas.yview_scroll(-int(event.delta/120),"units"))
        for column,text,width in ((0,"",28),(1,"Save",130),(2,"Name",180),(3,"Saved",140),(4,"",110)):
            ttk.Label(rows,text=text,style="Card.TLabel",foreground="#bccfe7",font=("Segoe UI",9,"bold"),
                      width=max(1,width//8)).grid(row=0,column=column,sticky="w",padx=(0,8),pady=(0,4))
        self.slot_checks={}
        self.slot_states={}
        self.slot_titles={}
        self.slot_times={}
        self.slot_inputs=[]
        ready=self.ready_open_slots(files)
        remembered=set(self.summary.get("remembered_slots") or [])
        self.slot_initial_checks=remembered.intersection(files)
        for index,name in enumerate(files,1):
            select=tk.BooleanVar(master=popup,value=name in remembered)
            check=ttk.Checkbutton(rows,variable=select,command=self.refresh_slot_picker)
            check.grid(row=index,column=0,sticky="w",pady=2)
            ttk.Label(rows,text=self.open_slot_label(name),style="Card.TLabel").grid(
                row=index,column=1,sticky="w",padx=(0,8))
            title=ttk.Label(rows,text=self.slot_title_text(name),style="Card.TLabel")
            title.grid(row=index,column=2,sticky="w",padx=(0,8))
            saved=ttk.Label(rows,text=self.slot_time_text(name),style="Card.TLabel",foreground="#bccfe7")
            saved.grid(row=index,column=3,sticky="w",padx=(0,8))
            status=ttk.Label(rows,style="Card.TLabel",text="Ready" if name in ready else "Needs opening",
                             foreground="#71efba" if name in ready else "#ffce80")
            status.grid(row=index,column=4,sticky="e",padx=(8,0))
            self.slot_checks[name]=select
            self.slot_states[name]=status
            self.slot_titles[name]=title
            self.slot_times[name]=saved
            self.slot_inputs.append(check)
        actions=ttk.Frame(panel)
        actions.pack(fill="x",pady=(10,0))
        ttk.Button(actions,text="Close",command=self.close_slot_picker).pack(side="right")
        self.slot_popup_open=ttk.Button(actions,text="Open selected",style="Go.TButton",command=self.open_selected_slots)
        self.slot_popup_open.pack(side="right",padx=(0,8))
        self.refresh_slot_picker()
        popup.deiconify()
        popup.grab_set()
        self.slot_inputs[0].focus_set()
        self.consume_slot_picker_offer()

    def consume_slot_picker_offer(self):
        if self.slot_dialog_offer==self.slot_offer_identity():
            stamp,_,scope,_=self.slot_dialog_offer
            if self.pending_slot_picker==(stamp,scope):
                self.pending_slot_picker=None

    def close_slot_picker(self,*,save=True):
        popup=self.slot_dialog
        if popup:
            if save:
                self.remember_slot_checks()
            self.slot_dialog=None
            self.slot_checks={}
            self.slot_titles={}
            self.slot_times={}
            popup.destroy()

    def open_selected_slots(self):
        if not self.slot_dialog or not self.can_open_slots():
            return
        stamp,offered,scope,selection=self.slot_dialog_offer
        chosen=tuple(name for name in offered if self.slot_checks[name].get())
        if not chosen:
            return
        if not self.remember_slot_checks():
            self.close_slot_picker(save=False)
            self.request_home_summary()
            return
        self.close_slot_picker(save=False)

        def operate(progress,_):
            import quick
            return quick.open_selected(progress,expected_stamp=stamp,files=chosen,
                                       expected_scope=scope,expected_selection=selection)

        self.start_request(Request("Open selected save slots","quick-open",operate))

    def build_single(self):
        header=ttk.Frame(self.single)
        header.pack(fill="x",pady=(0,4))
        ttk.Label(header,text="Upload one save",font=("Segoe UI",21,"bold"),foreground="#52e1cf").pack(side="left")
        self.single_back=ttk.Button(header,text="Back",command=self.show_home)
        self.single_back.pack(side="right")
        self.upload_preview_button=ttk.Button(header,text="Save Set Builder",command=self.show_upload_list_preview)
        self.upload_preview_button.pack(side="right",padx=(0,8))
        card=ttk.Frame(self.single,style="Card.TFrame",padding=(10,4))
        card.pack(fill="x")
        source_bar=ttk.Frame(card,style="Card.TFrame")
        source_bar.pack(fill="x")
        self.single_origin=tk.StringVar(master=self.root,value=LATEST_SESSION)
        if self.developer_mode:
            donor_bar=ttk.Frame(source_bar,style="Card.TFrame")
            donor_bar.pack(side="right",padx=(8,0))
            ttk.Label(donor_bar,text="Restore session",style="Card.TLabel").pack(side="left",padx=(0,6))
            self.single_session=ttk.Combobox(donor_bar,textvariable=self.single_origin,values=(LATEST_SESSION,DONOR_SESSION),
                                            state="readonly",width=20)
            self.single_session.pack(side="left")
            self.single_session.bind("<<ComboboxSelected>>",lambda event:self.load_single_targets())
        self.single_session_date=ttk.Label(source_bar,style="Card.TLabel",foreground="#bccfe7")
        self.single_session_date.pack(side="right",padx=(8,0))
        owner_area,self.single_session_label=self.reserved_label(source_bar,lines=1,style="Card.TLabel",
                                                                frame_style="Card.TFrame",font=("Segoe UI",10,"bold"))
        owner_area.pack(side="left",fill="x",expand=True)
        user_bar=ttk.Frame(card,style="Card.TFrame")
        user_bar.pack(fill="x",pady=(3,0))
        ttk.Label(user_bar,text="To",style="Card.TLabel").pack(side="left",padx=(0,9))
        self.single_user=tk.StringVar(master=self.root,value="")
        self.single_user_box=ttk.Combobox(user_bar,textvariable=self.single_user,state="disabled",width=24)
        self.single_user_box.pack(side="left")
        self.single_user_box.bind("<<ComboboxSelected>>",lambda event:self.single_changed())
        self.single_switch=tk.BooleanVar(master=self.root,value=False)
        self.single_switch_box=ttk.Checkbutton(user_bar,text="Switch user",variable=self.single_switch,
                                              command=self.switch_single_user)
        self.single_switch_box.pack(side="left",padx=(8,0))

        choices=ttk.Frame(self.single,padding=(0,5))
        choices.pack(fill="x")
        choices.columnconfigure(0,weight=1,uniform="upload-choice")
        choices.columnconfigure(1,weight=1,uniform="upload-choice")
        left=ttk.Frame(choices,style="Card.TFrame",padding=(10,4))
        left.grid(row=0,column=0,sticky="nsew",padx=(0,5))
        left_header=ttk.Frame(left,style="Card.TFrame")
        left_header.pack(fill="x")
        ttk.Label(left_header,text="Slot in downloaded session",style="Card.TLabel",
                  font=("Segoe UI",10,"bold")).pack(side="left")
        self.single_destination=ttk.Combobox(left,state="readonly",width=36)
        self.single_destination.pack(fill="x",pady=(3,0))
        self.single_destination.bind("<<ComboboxSelected>>",lambda event:self.single_changed())
        right=ttk.Frame(choices,style="Card.TFrame",padding=(10,4))
        right.grid(row=0,column=1,sticky="nsew",padx=(5,0))
        source_buttons=ttk.Frame(right,style="Card.TFrame")
        source_buttons.pack(fill="x")
        ttk.Label(source_buttons,text="Replacement file",style="Card.TLabel",
                  font=("Segoe UI",10,"bold")).pack(side="left")
        self.single_browse=ttk.Button(source_buttons,text="Browse…",command=self.browse_single)
        self.single_999=ttk.Button(source_buttons,text="999%",command=self.choose_999_save)
        self.single_999.pack(side="right")
        self.single_browse.pack(side="right",padx=(6,6))
        # Match the two selector rows even when the replacement header has buttons.
        left_header.configure(height=max(source_buttons.winfo_reqheight(),self.single_browse.winfo_reqheight()))
        left_header.pack_propagate(False)
        self.single_file_text=tk.StringVar(master=self.root,value="No file selected")
        self.single_file=ttk.Entry(right,textvariable=self.single_file_text,state="readonly",
                                   cursor="xterm",width=1)
        self.single_file.pack(fill="x",pady=(3,0))
        for parent,fields in (
            (left,("single_current_title","single_current_saved")),
            (right,("single_replacement_name","single_replacement_size")),
        ):
            for index,field in enumerate(fields):
                area,label=self.reserved_label(parent,lines=1,style="Card.TLabel",frame_style="Card.TFrame",
                                               foreground="#bccfe7")
                setattr(self,field,label)
                area.pack(fill="x",pady=(3,0) if index==0 else 0)
        self.refresh_single_file_preview()

        warning,self.single_warning=self.reserved_label(self.single,lines=1,foreground="#ffce80")
        warning.pack(fill="x",pady=(0,3))
        actions=ttk.Frame(self.single)
        actions.pack(fill="x")
        self.single_prepare=ttk.Button(actions,text="1   Prepare & encrypt",command=self.prepare_single)
        self.single_prepare.pack(side="left",padx=(0,7))
        self.single_send=ttk.Button(actions,text="2   Send to PS5",style="Go.TButton",command=self.send_single)
        self.single_send.pack(side="left")
        area,self.single_info=self.reserved_label(self.single,foreground="#87eae1")
        area.pack(fill="x",pady=(3,2))
        self.single_progress=self.reserve_progress(self.single)

    def build_upload_list_preview(self):
        style=ttk.Style(self.root)
        style.configure("Preview.TSpinbox",fieldbackground="#182638",foreground="#edf5ff",
                        insertcolor="#edf5ff",arrowcolor="#52e1cf",background="#253950",
                        bordercolor="#54728c",lightcolor="#253950",darkcolor="#253950",padding=(5,3))
        style.map("Preview.TSpinbox",fieldbackground=[("focus","#182638")],
                  foreground=[("disabled","#b4c6da")],bordercolor=[("focus","#52e1cf")])
        self.upload_preview.columnconfigure(0,weight=1)
        self.upload_preview.rowconfigure(5,weight=1)
        header=ttk.Frame(self.upload_preview)
        header.grid(row=0,column=0,sticky="ew",pady=(0,4))
        ttk.Label(header,text="Save Set Builder",font=("Segoe UI",21,"bold"),
                  foreground="#52e1cf").pack(side="left")
        ttk.Button(header,text="Back to Upload",command=self.leave_upload_list_preview).pack(side="right")
        ttk.Button(header,text="New set",command=lambda:self.set_preview_list([],"Untitled list")).pack(side="right",padx=(0,8))
        if self.developer_mode:
            ttk.Button(header,text="Example…",command=self.load_upload_preview_example).pack(side="right",padx=(0,8))
        self.upload_preview_load=ttk.Button(header,text="Load list…",command=self.show_saved_lists)
        self.upload_preview_load.pack(side="right",padx=(0,8))
        self.upload_preview_save=ttk.Button(header,text="Save list…",command=self.save_preview_list)
        self.upload_preview_save.pack(side="right",padx=(0,8))
        self.upload_preview_list_name=""
        self.upload_preview_recalled_folder=None
        self.upload_preview_download=None
        self.upload_preview_description="Untitled list"
        self.upload_preview_dirty=False
        self.upload_preview_draft_kept=True
        self.upload_preview_restore_pending=True
        note,self.upload_preview_reference=self.reserved_label(self.upload_preview,lines=1,foreground="#bccfe7")
        note.grid(row=1,column=0,sticky="ew",pady=(0,3))
        note,self.upload_preview_source_label=self.reserved_label(self.upload_preview,lines=2,foreground="#ffce80")
        note.grid(row=2,column=0,sticky="ew",pady=(0,3))

        form=ttk.Frame(self.upload_preview,style="Card.TFrame",padding=(8,4))
        form.grid(row=3,column=0,sticky="ew",pady=(0,5))
        self.upload_preview_slot=tk.StringVar(master=self.root,value="1")
        self.upload_preview_basis=tk.StringVar(master=self.root,value="Donor")
        self.upload_preview_title=tk.StringVar(master=self.root)
        self.upload_preview_file_text=tk.StringVar(master=self.root,value="No file selected")
        ttk.Label(form,text="Slot",style="Card.TLabel").pack(side="left",padx=(0,5))
        self.upload_preview_slot_control=ttk.Spinbox(form,from_=1,to=15,width=4,
                                                    textvariable=self.upload_preview_slot,style="Preview.TSpinbox")
        self.upload_preview_slot_control.pack(side="left")
        ttk.Label(form,text="Reference",style="Card.TLabel").pack(side="left",padx=(8,5))
        ttk.Combobox(form,textvariable=self.upload_preview_basis,values=preview.BASES,
                     state="readonly",width=9).pack(side="left")
        ttk.Label(form,text="Label",style="Card.TLabel").pack(side="left",padx=(8,5))
        ttk.Entry(form,textvariable=self.upload_preview_title,width=16).pack(side="left")
        self.upload_preview_apply=ttk.Button(form,text="Add save",width=12,style="Go.TButton",
                                             command=self.apply_upload_preview_row)
        self.upload_preview_apply.pack(side="right",padx=(6,0))
        ttk.Button(form,text="Browse…",command=self.browse_upload_preview_file).pack(side="right",padx=(6,0))
        ttk.Button(form,text="Library…",command=lambda:self.open_save_library(self.pick_library_save)).pack(
            side="right",padx=(6,0))
        ttk.Entry(form,textvariable=self.upload_preview_file_text,width=1,state="readonly").pack(
            side="left",fill="x",expand=True,padx=(8,0))
        mission_area,self.upload_preview_mission=self.reserved_label(self.upload_preview,lines=1,foreground="#bccfe7")
        mission_area.grid(row=4,column=0,sticky="ew",pady=(0,4))
        self.upload_preview_mission.configure(text="Mission · No file selected")

        actions=ttk.Frame(self.upload_preview)
        actions.grid(row=6,column=0,sticky="ew",pady=(5,0))
        self.upload_preview_remove=ttk.Button(actions,text="Remove",command=self.remove_upload_preview_row,state="disabled")
        self.upload_preview_remove.pack(side="right")
        self.upload_preview_new=ttk.Button(actions,text="New save",command=self.reset_upload_preview_form)
        self.upload_preview_new.pack(side="right",padx=(0,6))
        self.upload_preview_open=ttk.Button(actions,text="Open folder",command=self.open_local_save_set,state="disabled")
        self.upload_preview_open.pack(side="right",padx=(0,6))
        self.upload_preview_prepare=ttk.Button(actions,text="Prepare save set",command=self.prepare_local_save_set,
                                               style="Go.TButton",state="disabled")
        self.upload_preview_prepare.pack(side="right",padx=(0,6))
        self.upload_preview_encrypt=ttk.Button(actions,text="Encrypt",command=self.encrypt_upload_list,
                                               style="Go.TButton",state="disabled")
        self.upload_preview_encrypt.pack(side="right",padx=(0,6))
        self.upload_preview_send=ttk.Button(actions,text="Send to PS5",command=self.send_upload_list,
                                            style="Go.TButton",state="disabled")
        self.upload_preview_send.pack(side="right",padx=(0,6))
        status_area,self.upload_preview_status=self.reserved_label(actions,lines=2,foreground="#87eae1")
        status_area.pack(side="left",fill="x",expand=True,padx=(0,6))

        table=ttk.Frame(self.upload_preview)
        table.grid(row=5,column=0,sticky="nsew")
        columns=(("Slot",48),("Mission",146),("Saved",133),("Label",144),("File",89),
                 ("Reference",135),("Check",105))
        self.upload_preview_table=ttk.Treeview(table,columns=tuple(key for key,_ in columns),show="headings",
                                               style="Moses.Treeview",selectmode="browse",height=5)
        vertical=ttk.Scrollbar(table,command=self.upload_preview_table.yview)
        vertical.pack(side="right",fill="y")
        self.upload_preview_table.pack(side="left",fill="both",expand=True)
        self.upload_preview_table.configure(yscrollcommand=vertical.set)
        for key,width in columns:
            self.upload_preview_table.heading(key,text=key,anchor="w")
            self.upload_preview_table.column(key,width=width,minwidth=0,stretch=False)
        total=sum(width for _,width in columns)

        def fit_columns(event):
            available=max(1,event.width-4)
            weight=edge=0
            for key,width in columns:
                weight+=width
                next_edge=available*weight//total
                self.upload_preview_table.column(key,width=next_edge-edge)
                edge=next_edge

        self.upload_preview_table.bind("<Configure>",fit_columns)
        for basis,background,foreground in (("existing","#1b3943","#96efd4"),("donor","#302640","#ecd5fa")):
            self.upload_preview_table.tag_configure(basis,background=background,foreground=foreground)
            self.upload_preview_table.tag_configure(basis+"-review",background=background,foreground="#ffce80")
        self.upload_preview_table.bind("<<TreeviewSelect>>",lambda event:self.select_upload_preview_row())
        for variable in (self.upload_preview_slot,self.upload_preview_basis,self.upload_preview_title,self.upload_preview_file_text):
            variable.trace_add("write",lambda *_:self.refresh_builder_dirty())
        self.refresh_upload_preview_rows()

    def show_upload_list_preview(self):
        if self.view!="single" or self.busy or self.monitoring or self.shuttle_busy or self.transfer_queue.pending:
            return
        self.view="upload-preview"
        self.single.pack_forget()
        self.upload_preview.pack(fill="both",expand=True)
        self.root.title("Whiteshark   /   PS5   /   Save Set Builder")
        self.lock_builder_target()
        self.single_user_box.configure(state="disabled")
        self.single_switch_box.configure(state="disabled")
        self.refresh_builder_source()
        if self.upload_preview_restore_pending:
            self.upload_preview_restore_pending=False
            self.restore_builder_draft()

    def leave_upload_list_preview(self):
        if self.view!="upload-preview" or self.upload_preview_exporting:
            return
        self.upload_preview.pack_forget()
        self.view="single"
        self.single.pack(fill="both",expand=True)
        self.root.title("Whiteshark   /   PS5   /   Upload")
        self.refresh_single_user_controls()
        self.refresh()

    def load_upload_preview_example(self):
        if self.upload_preview_exporting:
            return
        try:
            owner,donor,rows=preview.load_example()
        except preview.PreviewError as exc:
            self.upload_preview_status.configure(text=str(exc))
            return
        self.set_preview_list(rows,f"Example owner · {owner or 'Unavailable'}   |   Donor · {donor or 'Unavailable'}")

    def set_preview_list(self,rows,description,*,name="",folder=None):
        if self.upload_preview_exporting:
            return False
        if self.builder_unsaved() and not messagebox.askyesno(
                "Replace current list?", "Replace the rows and any edits in the current draft?", parent=self.root):
            return False
        self.upload_preview_rows=rows
        self.upload_preview_export_checks.clear()
        self.upload_preview_export_path=None
        self.upload_preview_encrypted=False
        self.upload_preview_job=None
        self.upload_preview_verified_source=None
        self.upload_preview_recalled_folder=folder
        self.upload_preview_list_name=name
        self.upload_preview_description=description
        self.upload_preview_dirty=False
        self.reset_upload_preview_form()
        self.refresh_upload_preview_rows()
        self.keep_builder_draft()
        return True

    def save_preview_list(self):
        if self.upload_preview_exporting or not self.upload_preview_rows:
            return
        if self.builder_form_dirty():
            self.upload_preview_status.configure(text="Add the new row or save its changes first.")
            return
        name=simpledialog.askstring("Save list","List name",initialvalue=self.upload_preview_list_name,parent=self.root)
        if name is None:
            return
        name=" ".join(name.split())
        try:
            try:
                preview.save_named_list(name,self.upload_preview_rows)
            except FileExistsError:
                if not messagebox.askyesno("Replace saved list?",f'Replace “{name}”?',parent=self.root):
                    return
                preview.save_named_list(name,self.upload_preview_rows,replace=True)
        except (OSError,preview.PreviewError) as exc:
            self.upload_preview_status.configure(text=str(exc))
            return
        self.upload_preview_list_name=name
        self.upload_preview_description=f"Saved list · {name}"
        self.upload_preview_dirty=False
        self.refresh_builder_dirty()
        self.upload_preview_status.configure(text=f"Saved {len(self.upload_preview_rows)} rows.")
        self.keep_builder_draft()

    def builder_form_dirty(self):
        index=self.upload_preview_editing
        if index is None or index>=len(self.upload_preview_rows):
            return bool(self.upload_preview_file or self.upload_preview_title.get().strip())
        row=self.upload_preview_rows[index]
        return (self.upload_preview_file!=row.file
                or self.upload_preview_slot.get()!=str(row.slot)
                or self.upload_preview_basis.get()!=row.basis
                or self.upload_preview_title.get()!=row.title)

    def builder_unsaved(self):
        return self.upload_preview_dirty or self.builder_form_dirty()

    def refresh_builder_dirty(self):
        suffix=" · Unsaved changes" if self.builder_unsaved() else ""
        self.upload_preview_reference.configure(text=self.upload_preview_description+suffix)
        self.refresh_upload_preview_buttons()

    def keep_builder_draft(self):
        try:
            builder_state.save_working_list(self.upload_preview_rows,name=self.upload_preview_list_name,
                                            dirty=self.upload_preview_dirty)
        except (OSError,preview.PreviewError):
            self.upload_preview_draft_kept=False
            self.upload_preview_status.configure(text="Could not remember the working list. Use Save list to keep a copy.")
        else:
            self.upload_preview_draft_kept=True

    def restore_builder_draft(self):
        try:
            rows,name,dirty=builder_state.load_working_list()
        except (OSError,ValueError) as exc:
            message=str(exc) if isinstance(exc,preview.PreviewError) else "The previous working list could not be read."
            self.upload_preview_status.configure(text=message)
            return
        if rows:
            self.upload_preview_rows=rows
            self.upload_preview_list_name=name
            self.upload_preview_description=f"Restored list · {name}" if name else "Restored working list"
            self.upload_preview_dirty=dirty
            self.reset_upload_preview_form()
            self.refresh_upload_preview_rows()

    def lock_builder_target(self):
        owner=self.single_dest_user()
        self.upload_preview_target=owner
        self.upload_preview_target_label=next((name for name,user in self.single_users.items()
                                               if str(user.get("id") or "").lower()==str(owner or "").lower()),"")

    def builder_target_user(self):
        return self.upload_preview_target

    def refresh_builder_source(self):
        self.upload_preview_download=builder_state.last_download_evidence()
        self.refresh_builder_source_label()
        self.refresh_upload_preview_buttons()

    def builder_destination_problem(self):
        return builder_state.destination_problem(self.upload_preview_download,self.builder_target_user())

    def refresh_builder_source_label(self):
        download=self.upload_preview_download
        source=f"{download.label} · {download.stamp}" if download is not None else "Unavailable"
        target=self.upload_preview_target_label or "Unavailable"
        advice=self.builder_destination_problem()
        if not advice:
            advice="Prepare save set replaces the current local numbered folders."
        self.upload_preview_source_label.configure(text=f"Last download · {source} · Destination {target}\n{advice}")

    def show_saved_lists(self):
        if self.upload_preview_exporting:
            return
        try:
            names=preview.saved_list_names()
        except OSError:
            self.upload_preview_status.configure(text="The local saved lists could not be read.")
            return
        window=tk.Toplevel(self.root)
        window.title("Load list")
        window.transient(self.root)
        window.resizable(False,False)
        body=ttk.Frame(window,padding=16)
        body.pack(fill="both",expand=True)
        ttk.Label(body,text="Choose a saved list").pack(anchor="w",pady=(0,5))
        choices=ttk.Combobox(body,values=names,state="readonly",width=42)
        choices.pack(fill="x")
        if names:
            choices.current(0)
        else:
            choices.set("No named lists yet")
            choices.configure(state="disabled")
        actions=ttk.Frame(body)
        actions.pack(fill="x",pady=(10,0))

        def load(current=False):
            name=choices.get()
            try:
                rows=preview.load_prepared_save_set() if current else preview.load_named_list(name)
            except (OSError,preview.PreviewError) as exc:
                messagebox.showwarning("Could not load list",str(exc),parent=window)
                return
            if self.set_preview_list(rows,"Current prepared save set" if current else f"Saved list · {name}",
                                     name="" if current else name,
                                     folder=preview.SAVE_SETS/"Save set" if current else None):
                window.destroy()

        ttk.Button(actions,text="Open current save set",command=lambda:load(True)).pack(side="left",padx=(0,8))
        ttk.Button(actions,text="Cancel",command=window.destroy).pack(side="right")
        ttk.Button(actions,text="Load list",command=load,
                   state="normal" if names else "disabled",style="Go.TButton").pack(side="right",padx=(0,8))
        window.bind("<Escape>",lambda event:window.destroy())
        window.grab_set()
        choices.focus_set()

    def selected_upload_preview_index(self):
        selection=self.upload_preview_table.selection()
        return int(selection[0]) if selection else None

    def refresh_upload_preview_buttons(self):
        state="normal" if self.selected_upload_preview_index() is not None and not self.upload_preview_exporting else "disabled"
        self.upload_preview_remove.configure(state=state)
        self.upload_preview_prepare.configure(
            state="normal" if self.upload_preview_rows and not self.upload_preview_exporting else "disabled")
        self.upload_preview_save.configure(
            state="normal" if self.upload_preview_rows and not self.upload_preview_exporting else "disabled")
        self.upload_preview_load.configure(state="disabled" if self.upload_preview_exporting else "normal")
        self.upload_preview_apply.configure(state="disabled" if self.upload_preview_exporting else "normal")
        self.upload_preview_new.configure(state="disabled" if self.upload_preview_exporting else "normal")
        self.upload_preview_open.configure(
            state="normal" if (self.upload_preview_export_path or self.upload_preview_recalled_folder)
            and not self.upload_preview_exporting else "disabled")
        self.upload_preview_encrypt.configure(
            state="normal" if self.upload_preview_export_path and not self.upload_preview_exporting
            and not self.builder_form_dirty()
            and not self.builder_destination_problem() else "disabled")
        self.upload_preview_send.configure(
            state="normal" if self.upload_preview_encrypted and not self.upload_preview_exporting
            and not self.builder_form_dirty()
            and not self.builder_destination_problem()
            and self.upload_preview_verified_source==self.upload_preview_download else "disabled")

    def select_upload_preview_row(self):
        self.refresh_upload_preview_buttons()
        if not self.upload_preview_exporting and self.selected_upload_preview_index() is not None:
            self.edit_upload_preview_row()

    def refresh_upload_preview_rows(self,selected=None,reveal=None):
        rows=preview.ordered_rows(self.upload_preview_rows)
        table=self.upload_preview_table
        table.delete(*table.get_children())
        for index,row,condition in rows:
            if index in self.upload_preview_export_checks and condition=="Preview only":
                condition="Copied"
            tag=row.basis.lower()+("-review" if condition not in ("Preview only","Copied") else "")
            table.insert("","end",iid=str(index),values=(f"{row.slot:02}",row.mission or "Unavailable",
                         self.slot_saved_text(row.saved_at) or "Unavailable",
                         row.title,row.file_label,row.reference,condition),tags=(tag,))
        if selected is not None:
            table.selection_set(str(selected))
            table.see(str(selected))
        elif reveal is not None:
            table.see(str(reveal))
        conflicts=sum(condition=="Duplicate slot" for _,_,condition in rows)
        message=f"{len(rows)} rows · Final order by slot" if rows else "Choose a save from Library or Browse."
        if conflicts:
            message+=f" · {conflicts} rows share a destination slot"
        self.upload_preview_status.configure(text=message)
        self.refresh_builder_dirty()
        self.refresh_upload_preview_buttons()

    def reset_upload_preview_form(self):
        if self.upload_preview_exporting:
            return
        self.upload_preview_editing=None
        self.upload_preview_file=None
        self.upload_preview_metadata=None
        occupied={row.slot for row in self.upload_preview_rows}
        self.upload_preview_slot.set(str(next((slot for slot in range(1,16) if slot not in occupied),1)))
        self.upload_preview_basis.set("Donor")
        self.upload_preview_title.set("")
        self.upload_preview_file_text.set("No file selected")
        self.upload_preview_mission.configure(text="Mission · No file selected")
        self.upload_preview_apply.configure(text="Add save")
        self.upload_preview_table.selection_remove(*self.upload_preview_table.selection())
        self.refresh_upload_preview_buttons()

    def show_upload_preview_details(self,mission,saved_at):
        saved=self.slot_saved_text(saved_at) or "Unavailable"
        self.upload_preview_mission.configure(text=f"Mission · {mission or 'Unavailable'}    Saved · {saved}")

    def pick_library_save(self,entry,file):
        if self.upload_preview_exporting:
            return
        self.upload_preview_file=file
        self.upload_preview_metadata=entry.fixture_item
        self.upload_preview_file_text.set(entry.mission or file.name)
        if entry.label and not self.upload_preview_title.get().strip():
            self.upload_preview_title.set(entry.label)
        self.show_upload_preview_details(entry.mission,entry.saved_at)

    def browse_upload_preview_file(self):
        if self.upload_preview_exporting:
            return
        selected=filedialog.askopenfilename(parent=self.root,title="Choose a local file for the preview",
                                             filetypes=(("SARC files","SARC*"),("All files","*.*")))
        if not selected:
            return
        self.upload_preview_file=None
        self.upload_preview_metadata=None
        self.upload_preview_file_text.set("No file selected")
        self.show_upload_preview_details("","")
        try:
            self.upload_preview_file=preview.local_file(Path(selected))
        except preview.PreviewError as exc:
            self.upload_preview_status.configure(text=str(exc))
            return
        if self.upload_preview_editing is not None:
            row=self.upload_preview_rows[self.upload_preview_editing]
            if row.file==self.upload_preview_file:
                self.upload_preview_metadata=row.fixture_item
        self.upload_preview_file_text.set(self.upload_preview_file.name)
        details=preview.save_details(self.upload_preview_file,fixture_item=self.upload_preview_metadata)
        self.show_upload_preview_details(details.mission,details.saved_at)

    def apply_upload_preview_row(self):
        if self.upload_preview_exporting:
            return
        value=self.upload_preview_slot.get().strip()
        try:
            slot=int(value) if value.isascii() and value.isdecimal() and len(value)<=2 else None
            row=preview.draft_row(slot,self.upload_preview_file,self.upload_preview_basis.get(),
                                  self.upload_preview_title.get(),fixture_item=self.upload_preview_metadata)
        except (OSError,preview.PreviewError) as exc:
            self.upload_preview_status.configure(text=str(exc))
            return
        index=self.upload_preview_editing
        self.upload_preview_export_checks.clear()
        self.upload_preview_export_path=None
        self.upload_preview_encrypted=False
        self.upload_preview_job=None
        self.upload_preview_verified_source=None
        self.upload_preview_dirty=True
        if index is None:
            index=len(self.upload_preview_rows)
            self.upload_preview_rows.append(row)
            self.reset_upload_preview_form()
            self.refresh_upload_preview_rows(reveal=index)
        else:
            self.upload_preview_rows[index]=row
            self.refresh_upload_preview_rows(selected=index)
        self.keep_builder_draft()

    def edit_upload_preview_row(self):
        index=self.selected_upload_preview_index()
        if index is None:
            return
        row=self.upload_preview_rows[index]
        self.upload_preview_editing=index
        self.upload_preview_file=row.file
        self.upload_preview_metadata=row.fixture_item
        self.upload_preview_slot.set(str(row.slot))
        self.upload_preview_basis.set(row.basis)
        self.upload_preview_title.set(row.title)
        self.upload_preview_file_text.set(row.file.name)
        self.show_upload_preview_details(row.mission,row.saved_at)
        self.upload_preview_apply.configure(text="Save changes")

    def remove_upload_preview_row(self):
        if self.upload_preview_exporting:
            return
        index=self.selected_upload_preview_index()
        if index is None:
            return
        del self.upload_preview_rows[index]
        self.upload_preview_export_checks.clear()
        self.upload_preview_export_path=None
        self.upload_preview_encrypted=False
        self.upload_preview_job=None
        self.upload_preview_verified_source=None
        self.upload_preview_dirty=True
        self.reset_upload_preview_form()
        self.refresh_upload_preview_rows()
        self.keep_builder_draft()

    def prepare_local_save_set(self):
        if self.upload_preview_exporting or not self.upload_preview_rows:
            return
        if self.builder_form_dirty():
            self.upload_preview_status.configure(text="Add the new row or save its changes before preparing.")
            return
        rows=tuple(self.upload_preview_rows)
        events=queue.Queue()
        self.upload_preview_exporting=True
        self.upload_preview_export_path=None
        self.upload_preview_job=None
        self.upload_preview_encrypted=False
        self.upload_preview_verified_source=None
        self.upload_preview_export_checks.clear()
        self.refresh_upload_preview_rows(selected=self.selected_upload_preview_index())
        self.upload_preview_status.configure(text=f"Preparing 0 of {len(rows)} saves…")

        def copy_set():
            try:
                path=preview.prepare_save_set(rows,progress=lambda index:events.put(("row",index)))
            except (OSError,preview.PreviewError) as exc:
                events.put(("error",str(exc)))
            else:
                events.put(("done",path))

        def update():
            while True:
                try:
                    kind,value=events.get_nowait()
                except queue.Empty:
                    self.root.after(70,update)
                    return
                if kind=="row":
                    self.upload_preview_export_checks.add(value)
                    self.upload_preview_table.set(str(value),"Check","Copied")
                    self.upload_preview_table.see(str(value))
                    self.upload_preview_status.configure(
                        text=f"Verified {len(self.upload_preview_export_checks)} of {len(rows)} saves…")
                    continue
                self.upload_preview_exporting=False
                if kind=="done":
                    self.upload_preview_export_path=value
                    message=f"Prepared {len(rows)} saves. Open folder to view them."
                else:
                    self.upload_preview_export_checks.clear()
                    self.refresh_upload_preview_rows(selected=self.selected_upload_preview_index())
                    message=value
                self.upload_preview_status.configure(text=message)
                self.refresh_upload_preview_buttons()
                return

        threading.Thread(target=copy_set,daemon=True).start()
        self.root.after(70,update)

    def open_local_save_set(self):
        folder=self.upload_preview_export_path or self.upload_preview_recalled_folder
        if folder is not None:
            try:
                os.startfile(str(folder))
            except OSError:
                self.upload_preview_status.configure(text="The save-set folder could not be opened.")

    def encrypt_upload_list(self):
        if self.upload_preview_exporting or not self.upload_preview_export_path or self.builder_form_dirty():
            return
        self.refresh_builder_source()
        problem=self.builder_destination_problem()
        if problem:
            self.upload_preview_status.configure(text=problem)
            return
        source=self.upload_preview_download
        target=self.builder_target_user()
        rows=tuple(self.upload_preview_rows)
        events=queue.Queue()
        self.upload_preview_exporting=True
        self.upload_preview_encrypted=False
        self.upload_preview_job=None
        self.upload_preview_verified_source=None
        self.refresh_upload_preview_buttons()
        self.upload_preview_status.configure(text="Encrypting saves…")

        def work():
            try:
                job,_=upload_list.prepare(progress=lambda text:events.put(("status",text)),
                                          titles=upload_list.preview_titles(rows),
                                          to=target)
                upload_list.encrypt(job,progress=lambda text:events.put(("status",text)))
            except (Exception,SystemExit) as exc:
                events.put(("error",builder_state.operation_error(exc)))
            else:
                events.put(("encrypted",job))

        def update():
            while True:
                try:
                    kind,value=events.get_nowait()
                except queue.Empty:
                    self.root.after(70,update)
                    return
                if kind=="status":
                    self.upload_preview_status.configure(text=value)
                    continue
                self.upload_preview_exporting=False
                self.refresh_builder_source()
                if kind=="encrypted":
                    if self.upload_preview_download==source and not self.builder_destination_problem():
                        self.upload_preview_job=value
                        self.upload_preview_encrypted=True
                        self.upload_preview_verified_source=source
                        message="Encryption completed. Review the destination before sending."
                    else:
                        message="Last download or destination changed. Result invalidated."
                else:
                    message=value
                self.upload_preview_status.configure(text=message)
                self.refresh_upload_preview_buttons()
                return

        threading.Thread(target=work,daemon=True).start()
        self.root.after(70,update)

    def send_upload_list(self):
        job=self.upload_preview_job
        if (self.upload_preview_exporting or not self.upload_preview_encrypted or job is None
                or self.builder_form_dirty()):
            return
        self.refresh_builder_source()
        source=self.upload_preview_verified_source
        problem=self.builder_destination_problem()
        if problem or source!=self.upload_preview_download:
            self.upload_preview_status.configure(text=problem or "Last download changed. Prepared job invalidated.")
            self.upload_preview_job=None
            self.upload_preview_encrypted=False
            self.upload_preview_verified_source=None
            self.refresh_upload_preview_buttons()
            return
        if not messagebox.askyesno("Confirm destination",
                builder_state.send_confirmation(source,self.upload_preview_rows,self.upload_preview_target_label),
                default="no",icon="warning",parent=self.root):
            return
        self.refresh_builder_source()
        if self.upload_preview_download!=source or self.builder_destination_problem():
            self.upload_preview_status.configure(text="Last download or destination changed. Send stopped.")
            self.upload_preview_job=None
            self.upload_preview_encrypted=False
            self.upload_preview_verified_source=None
            self.refresh_upload_preview_buttons()
            return
        events=queue.Queue()
        self.upload_preview_exporting=True
        self.upload_preview_job=None
        self.upload_preview_encrypted=False
        self.upload_preview_verified_source=None
        self.refresh_upload_preview_buttons()
        self.upload_preview_status.configure(text="Sending to PS5…")

        def work():
            try:
                upload_list.send(job,progress=lambda text:events.put(("status",text)))
            except (Exception,SystemExit) as exc:
                events.put(("error",builder_state.operation_error(exc)))
            else:
                events.put(("sent",job))

        def update():
            while True:
                try:
                    kind,value=events.get_nowait()
                except queue.Empty:
                    self.root.after(70,update)
                    return
                if kind=="status":
                    self.upload_preview_status.configure(text=value)
                    continue
                self.upload_preview_exporting=False
                if kind=="sent":
                    message="Transfer completed."
                else:
                    message=f"{value} Check transfer history before trying again."
                self.upload_preview_status.configure(text=message)
                self.refresh_upload_preview_buttons()
                return

        threading.Thread(target=work,daemon=True).start()
        self.root.after(70,update)

    @staticmethod
    def single_caution(donor):
        source=("the 15-slot donor" if donor else "the selected download")
        return (f"The PS5 receives a full session. Every other slot and the settings come from {source}. "
                "PS5 changes made after that download could be overwritten.")

    @staticmethod
    def single_session_date_text(stamp):
        try:
            return datetime.strptime(stamp,"%Y%m%d-%H%M%S").strftime("%d %b %Y, %H:%M")
        except (ValueError,TypeError):
            return "Date unavailable"

    def refresh_single_file_preview(self):
        slot=self.single_slots.get(self.single_destination.get())
        metadata=self.single_slot_details.get(slot,{})
        title=metadata.get("title") or "Title unavailable"
        saved=self.slot_saved_text(metadata.get("savedAt")) or "Save date unavailable"
        self.single_current_title.configure(text=title if slot else "Choose a destination slot.")
        self.single_current_saved.configure(text=f"{slot} · {saved}" if slot else "")

        source=self.single_source
        if source is None:
            self.single_replacement_name.configure(text="Choose a local SARC file.")
            self.single_replacement_size.configure(text="")
            return
        try:
            size=source.stat().st_size
            if size>=1048576:
                size_text=f"{size/1048576:.2f} MiB"
            elif size>=1024:
                size_text=f"{size/1024:.1f} KiB"
            else:
                size_text=f"{size} B"
        except OSError:
            size_text="File size unavailable"
        self.single_replacement_name.configure(text=source.name)
        self.single_replacement_size.configure(text=size_text)

    def show_single(self):
        if self.view!="home" or self.busy or self.monitoring or self.summary_pending or self.transfer_queue.pending:
            return
        self.view="single"
        self.home.pack_forget()
        self.moses.pack_forget()
        self.workspace.pack_forget()
        self.single.pack(fill="both",expand=True)
        self.root.title("Whiteshark   /   PS5   /   Upload")
        self.single_origin.set(LATEST_SESSION)
        self.single_source=None
        self.single_file_text.set("No file selected")
        self.single_switch.set(False)
        self.single_user.set("")
        self.single_user_box.configure(values=(),state="disabled")
        self.load_single_targets()

    def load_single_targets(self):
        if self.view!="single" or self.busy or self.monitoring:
            return
        donor=self.using_donor()
        self.single_target=None
        self.single_ready=None
        self.single_slots={}
        self.single_slot_details={}
        self.single_users={}
        self.single_owner=None
        self.single_destination.configure(values=())
        self.single_destination.set("")
        self.single_switch.set(False)
        self.single_user.set("")
        self.single_user_box.configure(values=(),state="disabled")
        source_label="the donor" if donor else "this download"
        self.single_warning.configure(text=f"Full restore from {source_label}. Other slots and settings may overwrite newer PS5 progress.")
        self.single_session_label.configure(text="Reading the selected local session…")
        self.single_session_date.configure(text="")
        self.refresh_single_file_preview()

        def load(progress,_):
            import single_upload
            details=single_upload.targets(donor=True) if donor else single_upload.targets()
            return donor,details

        self.start_request(Request("Read upload destinations","single-load",load))

    @staticmethod
    def single_target_info(data):
        if not isinstance(data,dict):
            return None
        stamp,slots,profile,choices=(data.get(key) for key in ("stamp","slots","profile","choices"))
        if not isinstance(stamp,str) or not stamp or not profile or not isinstance(slots,list):
            return None
        names={}
        for choice in choices if isinstance(choices,list) else ():
            if not isinstance(choice,dict):
                continue
            slot=choice.get("slot")
            label=Window.slot_label(b.PREFIX+slot) if isinstance(slot,str) else None
            if not label:
                continue
            title=str(choice.get("title") or "").strip()
            saved=Window.slot_saved_text(choice.get("savedAt"))
            text=label
            if title:
                text+=" · "+title
            if saved:
                text+=" · "+saved
            names[text]=slot
        owner=data.get("owner")
        users=data.get("users")
        if not isinstance(owner,str) or not owner or not isinstance(users,list):
            return None
        return (stamp,profile,names,owner,users) if names else None

    def using_donor(self):
        return self.developer_mode and self.single_origin.get()==DONOR_SESSION

    def single_source_user_label(self):
        if not self.single_owner:
            return ""
        owner=str(self.single_owner).lower()
        return next((name for name,user in self.single_users.items()
                     if str(user.get("id") or "").lower()==owner),"")

    def lock_single_source_user(self):
        self.single_switch.set(False)
        self.single_user.set(self.single_source_user_label())

    def single_dest_user(self):
        if not self.single_owner:
            return None
        if not self.single_switch.get():
            return self.single_owner
        user=self.single_users.get(self.single_user.get())
        return user["id"] if user else None

    def single_selection(self):
        slot=self.single_slots.get(self.single_destination.get())
        user=self.single_dest_user()
        if self.single_target and slot and self.single_source and user:
            donor,stamp=self.single_target
            if donor==self.using_donor():
                return donor,stamp,slot,self.single_source,user
        return None

    def switch_single_user(self):
        if not self.single_switch.get():
            self.single_user.set(self.single_source_user_label())
        self.single_changed()
        self.refresh_single_user_controls()

    def refresh_single_user_controls(self,editable=True):
        ready=bool(self.single_users) and editable
        switching=ready and self.single_switch.get()
        if self.single_users and not self.single_switch.get():
            self.single_user.set(self.single_source_user_label())
        self.single_user_box.configure(state="readonly" if switching else "disabled")
        self.single_switch_box.configure(state="normal" if ready else "disabled")

    def single_changed(self):
        self.single_ready=None
        self.refresh_single_file_preview()
        self.single_info.configure(text="")
        self.refresh()

    def browse_single(self):
        if self.view!="single" or self.busy or self.monitoring or self.transfer_queue.pending:
            return
        selected=filedialog.askopenfilename(parent=self.root,title="Choose a decrypted SARC save",
                                             filetypes=(("Decrypted SARC saves","SARC*"),("All files","*.*")))
        if selected:
            self.single_source=Path(selected)
            self.single_file_text.set(str(self.single_source))
            self.single_file.xview_moveto(1)
            self.single_changed()

    def choose_999_save(self):
        if self.view!="single" or self.busy or self.monitoring or self.transfer_queue.pending:
            return
        source=b.app_root()/"saves"/"999"/"SARC0001"
        if not source.is_file() or source.stat().st_size<=0:
            self.single_info.configure(text="The 999% save is missing from this tool.")
            return
        self.single_source=source
        self.single_file_text.set("999% · "+str(source))
        self.single_file.xview_moveto(1)
        self.single_changed()

    def can_prepare_single(self):
        return (self.view=="single" and not self.busy and not self.monitoring
                and not self.shuttle_busy and not self.transfer_queue.pending)

    def prepare_single(self):
        selection=self.single_selection()
        if not selection or not self.can_prepare_single():
            return
        self.single_ready=None
        _,stamp,slot,source,_=selection

        def prepare(progress,_):
            import single_upload
            original=b.sha(source)
            job=single_upload.prepare(progress,stamp=stamp,slot=slot,source=source)
            b.require(b.sha(source)==original,"The source file changed while preparing. Choose it again.")
            return selection,Path(job),original

        self.start_request(Request("Prepare one save","single-prepare",prepare))

    def send_single(self):
        prepared=self.single_ready
        if not prepared or not self.can_prepare_single() or prepared[0]!=self.single_selection():
            return
        selection,job,source_digest=prepared
        donor,stamp,slot,source,user=selection
        session=DONOR_SESSION if donor else LATEST_SESSION
        user_label=next((name for name,item in self.single_users.items() if item["id"]==user),user)
        if not messagebox.askyesno(f"Restore full session for {user_label}?",
                f"{session}  /  {stamp}\nSource owner: {self.single_source_user_label()}\nDestination user: {user_label}\nDestination slot: {self.slot_label(b.PREFIX+slot)}\nReplacement file: {source.name}\n\n"
                f"{self.single_caution(donor)}\n\nSend the verified session now?",
                default="no",icon="warning",parent=self.root):
            return
        if not self.can_prepare_single() or self.single_ready!=prepared or self.single_selection()!=selection:
            return
        self.single_pending=prepared
        self.single_ready=None

        def send(progress,_):
            import single_upload
            targets=single_upload.targets(donor=True) if donor else single_upload.targets()
            info=self.single_target_info(targets)
            b.require(info and info[0]==stamp and slot in info[2].values() and info[3]==self.single_owner
                      and any(item.get("id")==user for item in info[4]),
                      "The chosen downloaded session changed. Review it and prepare again.")
            b.require(b.sha(source)==source_digest,"The source file changed. Prepare it again before sending.")
            return single_upload.send(progress,job=job,to=user)

        self.start_request(Request("Send one-save session to PS5","single-send",send))

    def finish_single(self,kind,data,error_suffix):
        self.single_progress.stop()
        self.single_progress.pack_forget()
        pending=getattr(self,"single_pending",None)
        self.single_pending=None
        if kind=="error":
            if (self.mode=="single-send" and pending and pending[0]==self.single_selection()
                    and not (pending[1]/"send.lock").exists()):
                self.single_ready=pending
            self.single_info.configure(text=data+error_suffix)
            if self.mode=="single-load":
                self.single_session_label.configure(text="Selected session unavailable.")
                self.single_session_date.configure(text="")
            return
        if self.mode=="single-load":
            donor,details=data
            info=self.single_target_info(details)
            if info is None:
                self.single_session_label.configure(text="No ready manual saves in this session.")
                self.single_session_date.configure(text="")
                message="Open a save slot from the latest download first."
                if self.developer_mode:
                    message="Open a save slot first, or choose another session."
                self.single_info.configure(text=message)
            elif donor==self.using_donor():
                stamp,profile,self.single_slots,self.single_owner,users=info
                self.single_slot_details={choice["slot"]:choice for choice in details.get("choices",())
                                          if isinstance(choice,dict) and choice.get("slot") in self.single_slots.values()}
                self.single_users=self.label_download_accounts(users)
                self.single_target=(donor,stamp)
                self.single_session_label.configure(text=f"Session owner · {self.single_source_user_label()}")
                self.single_session_date.configure(text=self.single_session_date_text(stamp))
                values=tuple(self.single_slots)
                self.single_destination.configure(values=values)
                if values:
                    self.single_destination.set(values[0])
                self.refresh_single_file_preview()
                self.lock_single_source_user()
                self.single_user_box.configure(values=tuple(self.single_users))
                self.refresh_single_user_controls()
                self.single_info.configure(text="")
        elif self.mode=="single-prepare":
            if data[0]==self.single_selection():
                self.single_ready=data
                self.single_info.configure(text="Verified session ready. Review the selection and confirm Send to PS5.")
            else:
                self.single_info.configure(text="The selection changed. Prepare the current selection before sending.")
        else:
            self.link=None
            self.single_info.configure(text=data)

    def refresh_single(self,working,transfer_blocked):
        self.open_single_button.configure(state="disabled" if working or self.summary_pending
                                          or self.transfer_queue.pending else "normal")
        if self.view!="single":
            return
        editable=not (working or self.transfer_queue.pending)
        self.single_back.configure(state="normal" if not working else "disabled")
        self.upload_preview_button.configure(state="normal" if editable and not self.shuttle_busy else "disabled")
        if self.developer_mode:
            self.single_session.configure(state="readonly" if editable else "disabled")
        self.single_destination.configure(state="readonly" if editable and self.single_slots else "disabled")
        self.refresh_single_user_controls(editable)
        self.single_browse.configure(state="normal" if editable else "disabled")
        self.single_999.configure(state="normal" if editable else "disabled")
        selection=self.single_selection()
        self.single_prepare.configure(state="normal" if selection and not transfer_blocked else "disabled")
        ready=self.single_ready and self.single_ready[0]==selection
        self.single_send.configure(state="normal" if ready and not transfer_blocked else "disabled")

    def build_moses(self):
        header=ttk.Frame(self.moses)
        header.pack(fill="x",pady=(0,6))
        ttk.Label(header,text="Moses",font=("Segoe UI",21,"bold"),foreground="#52e1cf").pack(side="left")
        self.moses_back=ttk.Button(header,text="Back",command=self.leave_moses)
        self.moses_back.pack(side="right")
        card=ttk.Frame(self.moses,style="Card.TFrame",padding=(12,6))
        card.pack(fill="x")
        self.moses_details=ttk.Label(card,style="Card.TLabel",font=("Segoe UI",10,"bold"),wraplength=550)
        self.moses_details.pack(anchor="w")
        self.build_moses_table(card)
        ttk.Label(self.moses,text="Send to PS5 uploads every save shown above. Other PS5 slots may be affected.",
                  foreground="#bccfe7",wraplength=550).pack(anchor="w",pady=(6,4))
        self.moses_send=ttk.Button(self.moses,text="Send to PS5",style="Go.TButton",command=self.send_moses)
        self.moses_send.pack(anchor="w")
        area,self.moses_info=self.reserved_label(self.moses,foreground="#87eae1")
        area.pack(fill="x",pady=(4,5))
        self.moses_progress=self.reserve_progress(self.moses)

    def build_moses_table(self,parent):
        self.moses_table=ttk.Frame(parent,style="Card.TFrame")
        columns=("kind","title","filename")
        self.moses_rows=ttk.Treeview(self.moses_table,columns=columns,show="headings",style="Moses.Treeview",selectmode="none")
        for column,label,width,stretch in zip(columns,("Save","In-game title","File"),(135,265,115),(False,True,False)):
            self.moses_rows.heading(column,text=label,anchor="w")
            self.moses_rows.column(column,width=width,minwidth=width if not stretch else 120,stretch=stretch)
        self.moses_scroll=ttk.Scrollbar(self.moses_table,command=self.moses_rows.yview)
        self.moses_rows.configure(yscrollcommand=self.moses_scroll.set)
        self.moses_rows.tag_configure("alternate",background="#203248")
        self.moses_rows.pack(side="left",fill="x",expand=True)

    def display_moses_rows(self,rows):
        self.moses_rows.delete(*self.moses_rows.get_children())
        if not rows:
            self.moses_table.pack_forget()
            return
        for index,row in enumerate(rows):
            tags=("alternate",) if index%2 else ()
            self.moses_rows.insert("","end",values=row,tags=tags)
        self.moses_rows.configure(height=min(len(rows),4))
        if len(rows)>4:
            self.moses_scroll.pack(side="right",fill="y",before=self.moses_rows)
        else:
            self.moses_scroll.pack_forget()
        self.moses_rows.yview_moveto(0)
        self.moses_table.pack(fill="x",pady=(6,0))

    def show_home(self):
        if self.busy or self.monitoring:
            return
        self.view="home"
        self.upload_preview.pack_forget()
        self.history_cancel.set()
        self.history_compare_cancel.set()
        self.history.pack_forget()
        self.workspace.pack_forget()
        self.moses.pack_forget()
        self.single.pack_forget()
        self.home.pack(fill="both",expand=True)
        self.root.title("Whiteshark   /   PS5")
        self.request_home_summary()

    def show_moses(self):
        if not self.developer_mode or self.view=="moses" or self.busy or self.monitoring or self.summary_pending:
            return
        self.moses_return=self.view
        self.view="moses"
        self.home.pack_forget()
        self.workspace.pack_forget()
        self.single.pack_forget()
        self.moses.pack(fill="both",expand=True)
        self.root.title("Whiteshark   /   PS5   /   Moses")
        self.moses_data={}
        self.moses_details.configure(text="Loading the local Moses session…")
        self.display_moses_rows([])
        self.moses_info.configure(text="")
        def load(_):
            import quick
            return quick.load_moses()
        self.run_moses(load,"moses-load")

    def leave_moses(self):
        if self.busy or self.monitoring:
            return
        if self.moses_return=="workspace":
            self.show_workspace()
        else:
            self.show_home()

    def can_send_moses(self):
        return bool(self.moses_data.get("can_restore") and self.moses_data.get("moses_id") and self.moses_data.get("moses_rows"))

    def send_moses(self):
        if (self.view!="moses" or self.busy or self.monitoring or self.shuttle_busy
                or self.transfer_queue.pending or not self.can_send_moses()):
            return
        expected_id=self.moses_data["moses_id"]
        if self.wait_for_garlic() and not messagebox.askyesno(
                "Queue Moses send?", "Send the displayed Moses session when Garlic is online? This can replace newer PS5 progress.",
                default="no",icon="warning"):
            return

        def send(progress,_):
            import quick
            return quick.restore(progress,expected_id=expected_id)

        self.submit(Request("Send Moses to PS5","moses-send",send))

    def run_moses(self,operation,mode):
        self.moses_progress.pack(fill="x")
        self.moses_progress.start(12)
        self.run(operation,mode)

    def show_workspace(self):
        if not self.developer_mode or self.busy or self.monitoring:
            return
        self.view="workspace"
        self.home.pack_forget()
        self.moses.pack_forget()
        self.single.pack_forget()
        self.workspace.pack(fill="both",expand=True)
        self.root.title("Whiteshark   /   PS5 Batch 15")
        if not self.workspace_loaded:
            self.build_workspace()
            self.root.after(250,self.check)
        elif self.link:
            self.display_connection(self.link)
        self.refresh()

    def size_window(self,preferred,minimum):
        width=self.root.winfo_screenwidth()-40
        height=self.root.winfo_screenheight()-95
        self.root.minsize(min(minimum[0],width),min(minimum[1],height))
        self.root.geometry(f"{min(preferred[0],width)}x{min(preferred[1],height)}")

    def request_home_summary(self,*,fresh=False):
        if self.summary_pending and not fresh:
            return
        self.summary_pending=True
        self.home_summary_epoch+=1
        epoch=self.home_summary_epoch
        self.refresh()
        def read():
            try:
                import quick
                data=quick.summary()
            except (Exception,SystemExit):
                data={"download":"The local inbox could not be checked. Refresh or download the save again.",
                      "batch":"Batch status unavailable."}
            self.events.put(("home_summary",(epoch,data)))
        threading.Thread(target=read,daemon=True).start()

    def quick_action(self,action):
        if action in ("keep","send") and not self.developer_mode:
            return
        if action!="keep" and self.runtime_missing:
            return
        if self.view!="home" or self.busy or self.monitoring or self.summary_pending or self.transfer_queue.pending:
            return
        if action!="keep" and self.shuttle_busy:
            return
        if action=="retry" and self.slot_offer()[1]:
            return
        if action!="download" and not self.summary.get(f"can_{action}"):
            return
        switch_user=self.download_switch.get() if action=="download" else False
        expected_id=self.summary.get("batch_id")
        pending_stamp=self.summary.get("pending_stamp")
        if action=="send":
            if not expected_id:
                return
            if self.wait_for_garlic() and not messagebox.askyesno(
                    "Queue 15-save send?", f"{self.summary['batch']}\n\nSend this session when Garlic is online? "
                    "This can replace newer PS5 progress.",default="no",icon="warning"):
                return

        def operate(progress,snapshot):
            import quick
            if action=="send":
                return quick.send(progress,expected_id=expected_id)
            if action=="download":
                return quick.download(progress,expected_identity=snapshot,switch_user=switch_user)
            if action=="retry":
                return quick.retry_decrypt(progress,expected_stamp=pending_stamp)
            return quick.keep(progress)

        def download_target():
            import quick
            return quick.download_identity()

        label={"download":"Download from PS5","send":"Send prepared 15","keep":"Keep as Moses",
               "retry":"Retry decryption"}[action]
        self.submit(Request(label,f"quick-{action}",operate,download_target if action=="download" else None),
                    queueable=action!="keep")

    def build_workspace(self):
        root=self.root
        top=ttk.Frame(self.workspace,padding=(14,8,14,0))
        top.pack(fill="x")
        ttk.Label(top,text="WHITESHARK    /    PS5   ·   BATCH 15",font=("Segoe UI",14,"bold"),foreground="#52e1cf").pack(side="left")
        self.tools=[]
        def action(parent,label,fn):
            w=ttk.Button(parent,text=label,command=fn)
            w.pack(side="right",padx=3)
            self.tools.append(w)
            return w
        self.workspace_home=action(top,"Home",self.show_home)
        self.workspace_moses=action(top,"Load Moses",self.show_moses)
        toolbar=ttk.Frame(self.workspace,padding=(14,3,14,0))
        toolbar.pack(fill="x")
        action(toolbar,"Reset all",lambda:self.fill({}))
        action(toolbar,"Animal tests 15",self.animals)
        action(toolbar,"Import files",self.files)
        self.source_button=action(toolbar,"",self.choose)
        bar=ttk.Frame(self.workspace,padding=(14,5,14,9))
        bar.pack(fill="x")
        self.connect=action(bar,"Check PS5",self.check)
        self.pair=action(bar,"Pair PS5",self.pairing)
        area,self.linktext=self.reserved_label(bar,foreground=STATUS_WARN)
        self.linktext.configure(text="PS5   ·   Checking connection…")
        area.pack(side="left",fill="x",expand=True)
        bottom=ttk.Frame(self.workspace,padding=(12,3,12,8))
        bottom.pack(side="bottom",fill="x")
        area,self.info=self.reserved_label(bottom,foreground="#87eae1")
        area.pack(fill="x",pady=(0,4))
        self.send=action(bottom,"2   Send to PS5",self.transfer)
        self.send.configure(style="Go.TButton")
        self.prepare=action(bottom,"1   Encrypt saves",self.stage)
        self.folder=action(bottom,"Open copy",lambda:os.startfile(self.job))
        ttk.Label(self.workspace,text="    The entire session goes to Whiteshark. Rows marked Keep use the base session’s save and subtitle.",foreground="#bccfe7").pack(anchor="w",pady=4)
        rail="#182638"
        rail_area=ttk.Frame(self.workspace)
        rail_area.pack(side="right",fill="y",padx=(8,14),pady=4)
        rail_scroll=ttk.Scrollbar(rail_area)
        rail_scroll.pack(side="right",fill="y")
        rail_view=tk.Canvas(rail_area,bg=rail,width=174,highlightthickness=0,yscrollcommand=rail_scroll.set)
        rail_view.pack(side="left",fill="y")
        rail_scroll.configure(command=rail_view.yview)
        self.sidebar=tk.Frame(rail_view,bg=rail,padx=9,pady=8)
        rail_frame=rail_view.create_window(0,0,anchor="nw",window=self.sidebar)
        rail_view.bind("<Configure>",lambda event:rail_view.itemconfigure(rail_frame,width=event.width))
        self.sidebar.bind("<Configure>",lambda _:rail_view.configure(scrollregion=rail_view.bbox("all")))
        self.sidebar.grid_columnconfigure(1,weight=1)
        self.count=tk.Label(self.sidebar,text="Encryption",bg=rail,fg="#edf5ff",font=("Segoe UI",10,"bold"),anchor="w")
        self.count.grid(row=0,columnspan=2,sticky="ew")
        self.meter=tk.Canvas(self.sidebar,height=4,width=1,highlightthickness=0,bg="#34475f")
        self.meter.grid(row=1,columnspan=2,sticky="ew",pady=(6,8))
        self.fill_bar=self.meter.create_rectangle(0,0,0,4,fill="#69efa1",outline="")
        self.meter.bind("<Configure>",lambda _:self.update_count())
        scroll=ttk.Scrollbar(self.workspace)
        scroll.pack(side="right",fill="y")
        c=tk.Canvas(self.workspace,bg="#101927",highlightthickness=0,yscrollcommand=scroll.set)
        c.pack(fill="both",expand=True)
        scroll.configure(command=c.yview)
        def scroll_workspace(event):
            if self.view!="workspace":
                return
            widget=root.winfo_containing(event.x_root,event.y_root)
            while widget is not None:
                if widget in (c,rail_view):
                    widget.yview_scroll(-int(event.delta/120),"units")
                    return "break"
                widget=widget.master

        root.bind("<MouseWheel>",scroll_workspace,add="+")
        panel=ttk.Frame(c,padding=12)
        frame=c.create_window(0,0,anchor="nw",window=panel)
        c.bind("<Configure>",lambda e:c.itemconfigure(frame,width=e.width))
        panel.bind("<Configure>",lambda e:c.configure(scrollregion=c.bbox("all")))
        panel.columnconfigure(1,weight=2)
        panel.columnconfigure(2,weight=1)
        for col,t in enumerate(("SLOT   /   FILE","DECRYPTED SAVE","GAME TITLE + PS5 SUBTITLE")):
            ttk.Label(panel,text=t,foreground="#89b1d0").grid(row=0,column=col,sticky="w",padx=4)
        for i,k in enumerate(b.SLOTS,1):
            ttk.Label(panel,text=f"{i:02}   {k}").grid(row=i,column=0,padx=4)
            src,title=tk.StringVar(),tk.StringVar()
            widgets=[ttk.Entry(panel,width=20,textvariable=src),ttk.Entry(panel,width=16,textvariable=title),
                     ttk.Button(panel,text="Browse",command=lambda k=k:self.pick(k)),
                     ttk.Button(panel,text="Keep",command=lambda k=k:self.setrow(k))]
            for col,w in enumerate(widgets,1):
                w.grid(row=i,column=col,padx=3,pady=2,sticky="ew")
            self.rows[k]=(src,title,widgets)
            self.sidebar.grid_rowconfigure(i+1,weight=1,uniform="slots")
            tk.Label(self.sidebar,text=f"{i:02}   {k}",font=("Segoe UI",9),fg="#c7daee",bg=rail,
                     anchor="w",pady=0).grid(row=i+1,column=0,sticky="ew",padx=(0,10))
            badge=tk.Label(self.sidebar,width=12,font=("Segoe UI",9,"bold"),anchor="e",bg=rail,pady=0)
            badge.grid(row=i+1,column=1,sticky="ew")
            self.badges[k]=badge
            self.states[k]="Keep"
            for var in (src,title):
                var.trace_add("write",lambda *args,key=k:self.changed(key))
        self.workspace_loaded=True
        self.fill({})
        if workflow.LAST.exists():
            try:
                job,self.source,plan=workflow.restore()
                self.fill(plan)
                self.job=job
                self.cached=b.verified_cache(job)
                if self.cached:self.mark_cached()
                else:
                    for key in b.verified_keys(job):self.mark(key,"Verified")
                self.refresh()
            except Exception:
                self.fill({})
                self.info.configure(text="Last batch unavailable. Select your files again.")
        elif b.PRESET.exists() or b.ANIMALS.is_dir():
            self.animals()

    def monitor(self):
        if (self.view!="workspace" or self.busy or self.monitoring or self.shuttle_busy
                or self.transfer_queue.pending or self.root.grab_current()):
            self.root.after(5000,self.monitor)
            return
        self.monitoring=True
        self.refresh()
        source=self.source
        def watch():
            try:
                status=connection.check(source,lambda _:None)
            except (Exception,SystemExit) as exc:
                status=str(exc) if isinstance(exc,b.Blocked) else "Waiting for Shuttle"
            self.events.put(("monitor",(source,status)))
        threading.Thread(target=watch,daemon=True).start()

    def display_connection(self,data):
        self.link=data
        self.checked_source=self.source
        self.pairing_unavailable_source=None
        self.missing_pairing_source=None
        label="Paired" if data.paired else "Pairing needed"
        self.root.title("Whiteshark   /   PS5 Batch 15   /   Auto   ·   "+b.target_name())
        self.linktext.configure(text=f"PS5 connected    ·    {label}    ·    {data.firmware}    ·    "+(data.issue or b.target_name()+" verified"),
                                foreground="#71efba" if data.ready else "#ffce80")

    def setrow(self,k,path=None,title=""):
        src,name,widgets=self.rows[k]
        src.set(str(path) if path else "")
        name.set(title)
        widgets[0].xview_moveto(1)
        widgets[-1].configure(text="Reset" if path else "Keep")

    def fill(self,plan):
        for k in b.SLOTS:
            self.setrow(k,*plan.get(k,()))
        self.changed()

    def animals(self):
        if b.PRESET.exists():
            try:
                plan=b.locked_plan()
                self.source=b.BASE
                self.fill(plan)
                self.info.configure(text="Animal tests 15 is locked. Encrypt saves creates a fresh copy. Edits here affect only that copy.")
            except (OSError,b.Blocked):
                self.fill({})
                self.info.configure(text="Locked preset missing or changed. No preset loaded.")
            return
        try:
            pointer=private_root()/"animals15.txt"
            if not pointer.exists():
                self.fill(b.animal_plan())
                return
            work=read_animal_workspace_pointer(pointer)
            entries=json.loads((work/"matrix.json").read_bytes())["files"]
            plan={e["key"]:(work/e["name"]/e["key"],e["subtitle"]) for e in entries}
            b.require(list(plan)==b.SLOTS and all(b.sha(plan[e["key"]][0])==e["sha256"] for e in entries),"Animal matrix changed")
            self.fill(plan)
            if self.prepared_job_name and self.source==b.DEFAULT:
                job=private_root()/self.prepared_job_name
                if b.review(job)=={e["key"]:[e["sha256"],e["subtitle"]] for e in entries} and json.loads((job/"plan.json").read_bytes())["source"]==self.source.name:
                    self.job=job
                    self.root.title("Whiteshark   /   PS5 Batch 15   /   All 15 prepared")
                    self.info.configure(text="15 saves and subtitles verified locally. Ready for Garlic and Shuttle.")
                    self.refresh()
        except Exception:
            self.info.configure(text="Animal inputs unavailable or changed. Browse to choose the files.")

    def choose(self):
        path=filedialog.askdirectory(initialdir=b.session_root())
        if path:
            self.source=Path(path)
            self.changed()

    def pick(self,k):
        path=filedialog.askopenfilename()
        if path:
            self.setrow(k,path,Path(path).parent.name+" · "+k)

    def files(self):
        paths=sorted(map(Path,filedialog.askopenfilenames()),key=lambda p:str(p).casefold())
        if len(paths)>15:
            return messagebox.showwarning("Batch 15","Choose at most 15 files.")
        if paths:
            self.fill({k:(p,p.name+" · "+k) for k,p in zip(b.SLOTS,paths)})

    def mark(self,key,status):
        self.states[key]=status
        color={"Verified":"#69efa1","Failed":"#ff8b89","Dirty":"#ffc678",
               "Checking":"#60d8ff","Encrypting":"#60d8ff"}.get(status,"#98aabd")
        self.badges[key].configure(text=("✓  " if status=="Verified" else "")+status,foreground=color)
        if status in ("Checking","Encrypting"):self.active_slot=key
        elif self.active_slot==key:self.active_slot=None
        self.update_count()

    def update_count(self):
        n=sum(bool(a.get().strip()) for a,_,_ in self.rows.values())
        done=sum(x=="Verified" for x in self.states.values())
        self.count.configure(text=f"Encryption    {done} / {n} verified")
        self.meter.coords(self.fill_bar,0,0,self.meter.winfo_width()*done/max(1,n),4)

    def mark_cached(self):
        for key,(a,_,_) in self.rows.items():
            self.mark(key,"Verified" if a.get().strip() else "Keep")

    def changed(self,key=None):
        for k in ([key] if key else self.rows):
            dirty=self.states[k] in ("Verified","Dirty")
            self.mark(k,("Dirty" if dirty else "Pending") if self.rows[k][0].get().strip() else "Keep")
        self.job=None
        self.cached=False
        if self.checked_source and self.source!=self.checked_source:
            self.link=None
            self.linktext.configure(text="Base changed   ·   Click Check PS5 to verify the profile",foreground="#ffce80")
        self.root.title("Whiteshark   /   PS5 Batch 15")
        self.info.configure(text="Step 1 reuses matching encrypted saves. Step 2 sends the full session after confirmation.")
        self.refresh()

    def refresh(self):
        working=self.busy or self.monitoring
        self.refresh_pairing_status()
        self.refresh_console_instructions()
        pending=self.transfer_queue.pending is not None
        actions_busy=working or pending
        transfer_blocked=actions_busy or self.shuttle_busy or self.runtime_missing
        can_cancel=self.engine_active and self.transfer_cancel_token is not None and not self.transfer_cancel_running
        self.transfer_cancel_button.configure(state="normal" if can_cancel else "disabled")
        self.queue_option.configure(state="disabled" if actions_busy or self.runtime_missing else "normal")
        self.queue_cancel.configure(state="normal" if pending else "disabled")
        can_load="disabled" if working or self.summary_pending else "normal"
        if self.developer_mode:
            self.open_workspace.configure(state="disabled" if working else "normal")
            self.open_moses.configure(state=can_load)
            self.moses_back.configure(state="disabled" if working else "normal")
            self.moses_send.configure(state="normal" if self.can_send_moses() and not transfer_blocked else "disabled")
        for action,button in self.home_buttons.items():
            allowed=action=="download" or self.summary.get(f"can_{action}")
            if action=="open":
                allowed=bool(self.slot_offer()[1])
            if action=="retry" and self.slot_offer()[1]:
                allowed=False
            if action=="keep" and self.summary.get("can_retry"):
                allowed=False
            if action=="send":
                allowed=allowed and self.summary.get("batch_id")
            blocked=actions_busy if action=="keep" else transfer_blocked
            button.configure(state="normal" if allowed and not blocked and not self.summary_pending else "disabled")
        self.refresh_download_profile_controls()
        self.refresh_slot_picker()
        self.refresh_single(working,transfer_blocked)
        if self.view!="workspace" or not self.workspace_loaded:
            return
        n=sum(bool(a.get().strip()) for a,_,_ in self.rows.values())
        self.update_count()
        self.source_button.configure(text="Locked base" if self.source==b.BASE else "Base   "+self.source.name)
        for w in self.tools+[w for _,_,ws in self.rows.values() for w in ws]:
            w.configure(state="disabled" if actions_busy else "normal")
        self.workspace_home.configure(state="disabled" if working else "normal")
        self.connect.configure(state="disabled" if transfer_blocked else "normal")
        self.workspace_moses.configure(state=can_load)
        self.folder.configure(state="normal" if self.job and not working else "disabled")
        locked=bool(self.job and (self.job/"send.lock").exists())
        self.prepare.configure(text="New transfer copy" if locked and self.cached else "1   Verified" if self.cached else "1   Encrypt saves",
                               state="normal" if n and not transfer_blocked and (not self.cached or locked) else "disabled")
        link=self.link
        self.pair.configure(text="Use saved pairing" if link and link.saved and not link.paired else "Paired" if link and link.paired else "Pair PS5",
                            state="normal" if self.can_pair_workspace() and not transfer_blocked else "disabled")
        sendable=(link and link.ready) or self.wait_for_garlic()
        self.send.configure(state="normal" if self.job and self.cached and sendable and not transfer_blocked and not locked else "disabled")

    def describe_download_result(self, kind, message):
        if kind=="done":
            self.console_observation=None
            self.missing_pairing_source=None
            self.pairing_unavailable_source=None
            self.link=connection.Status("",True,True,"")
            self.checked_source=self.source
        elif kind=="error" and isinstance(message,str):
            if message.startswith(("Saved PS5 pairing could not be loaded.","Shuttle could not load the saved pairing.")):
                self.console_observation=connection.ConsoleObservation("saved",message,True)
                self.missing_pairing_source=None
                self.pairing_unavailable_source=None
                self.link=None
                self.checked_source=None
            elif message.startswith("No matching Shuttle pairing."):
                self.console_observation=None
                self.missing_pairing_source=self.source
                self.link=None
                return "PS5 pairing needed. This installation has no usable pairing for the detected console."
        return message

    @staticmethod
    def console_observation_label(observation):
        label,color=CONSOLE_LABELS[observation.state]
        if observation.state=="offline" and observation.saved:
            label+=" · Pairing saved"
        return label,color

    @staticmethod
    def observe_checked_console(data):
        state="paired" if data.paired else "saved" if data.saved else "needs_pairing"
        return connection.ConsoleObservation(state,data.issue,data.saved)

    def observe_failed_console_check(self,message):
        previous=self.console_observation
        if str(message).startswith("Waiting for your PS5"):
            self.console_observation=connection.ConsoleObservation("offline",str(message),
                                                                   bool(previous and previous.saved))
        else:
            self.console_observation=connection.ConsoleObservation("unknown",str(message))

    def refresh_pairing_status(self):
        if getattr(self,"pairing_running",False) or self.monitoring or (self.busy and self.mode=="check"):
            label,color="Checking…",STATUS_NEUTRAL
        elif getattr(self,"console_observation",None) is not None:
            label,color=self.console_observation_label(self.console_observation)
            self.pairing_status.configure(text=label,foreground=color)
            return
        elif self.link is not None and self.checked_source==self.source:
            label,color=("Paired",STATUS_GOOD) if self.link.paired else ("Pairing needed",STATUS_WARN)
        elif getattr(self,"missing_pairing_source",None)==self.source:
            label,color="Pairing needed",STATUS_WARN
        elif self.pairing_unavailable_source==self.source:
            label,color="Unavailable",STATUS_WARN
        elif self.busy and self.mode in TRANSFER_MODES:
            label,color="Not yet confirmed",STATUS_NEUTRAL
        else:
            label,color="Unknown",STATUS_NEUTRAL
        self.pairing_status.configure(text=f"PS5 pairing · {label}",foreground=color)

    def start_home_pairing(self,*,retry=False):
        if (self.pairing_running or (self.pairing_attempted and not retry) or self.busy or self.monitoring
                or self.shuttle_busy or self.runtime_missing or self.transfer_queue.pending):
            return
        if not retry and self.link is not None and self.checked_source==self.source and self.link.paired:
            return
        self.pairing_attempted=True
        self.pairing_running=True
        self.setup_pairing_note=""
        self.console_download_stopped=False
        self.busy=True
        self.mode="pair"
        self.refresh()

        def work():
            try:
                result=connection.prepare_pairing(lambda msg:self.events.put(("status",msg)))
                observed=("paired" if result.paired else "saved" if result.saved else "online_unknown")
                observation=connection.ConsoleObservation(observed,result.issue,result.saved)
                self.events.put(("home_pairing",(result,observation)))
            except (Exception,SystemExit) as exc:
                msg=str(exc) if isinstance(exc,b.Blocked) else "PS5 pairing check failed."
                try:
                    state=connection.sh.api("GET","/api/state") if connection.sh.engine_listening() else None
                except (Exception,SystemExit):
                    state=None
                try:
                    observation=connection.observe_console(state)
                    if observation.state=="paired":
                        fw=state["console"]["firmware"]
                        msg=connection.download_status(fw,state)
                except (Exception,SystemExit):
                    observation=connection.ConsoleObservation("unknown",msg)
                self.events.put(("home_pairing",(msg,observation)))

        threading.Thread(target=work,daemon=True).start()

    def can_pair_workspace(self):
        link=self.link
        observation=self.console_observation
        return (link is not None and self.checked_source==self.source and not link.paired
                and (not link.issue or (link.saved and link.issue==connection.SAVED_PAIRING_UNAVAILABLE))
                and self.transfer_queue.state=="online"
                and (observation is None or observation.state in ("needs_pairing","saved")))

    def pairing(self):
        if not self.setup_idle() or not self.can_pair_workspace():
            return
        reuse=self.link.saved
        if messagebox.askokcancel("PS5 pairing","Reload this console’s saved Whiteshark Shuttle pairing?" if reuse else
                "Open Data Transfer on the PS5 and select the pairing host shown by Whiteshark Shuttle. No saves will be sent."):
            self.check("reuse" if reuse else "pair")

    def check(self,action="check"):
        if self.view!="workspace" or self.busy or self.monitoring or self.shuttle_busy or self.transfer_queue.pending:return
        self.console_download_stopped=False
        self.console_observation=None
        self.link=None
        self.pairing_unavailable_source=None
        self.missing_pairing_source=None
        self.linktext.configure(text="PS5   ·   Checking…",foreground="#ffce80")
        plan={k:(Path(a.get().strip().strip('"')),t.get()) for k,(a,t,_) in self.rows.items() if a.get().strip()}
        job=self.job
        def inspect(progress):
            if not job and plan and all(p.is_file() for p,_ in plan.values()):
                ready=b.find_ready(plan,self.source)
                if ready:self.events.put(("cached",ready))
            return connection.check(self.source,progress,action)
        self.run(inspect,"check")

    def stage(self):
        if self.busy or self.monitoring or self.shuttle_busy or self.transfer_queue.pending: return
        plan={}
        for k,(a,t,_) in self.rows.items():
            path=a.get().strip().strip('"')
            if path or t.get():
                if not Path(path).is_file() or not t.get().strip() or len(t.get().encode())>127:
                    return messagebox.showwarning(k,"Choose a save and a subtitle of 1–127 UTF-8 bytes, or reset the row.")
                plan[k]=(Path(path),t.get())
        if self.job and (self.job/"send.lock").exists():
            if not messagebox.askyesno("New transfer copy","A transfer already started for this batch. Check the console first. Create a new copy for a separate send?",default="no"):return
        if not messagebox.askokcancel("Step 1 · Encrypt saves",
                f"Check {len(plan)} slots and reuse verified files. Only unmatched saves go to Garlic for encryption and verification. Nothing will be sent to the PS5."):return
        source=self.source

        def slot(k,status):self.events.put(("slot",(k,status)))
        def prepared(job):self.events.put(("prepared",job))

        def target():
            identity=b.profile(source)[:2]
            inputs=tuple((key,path.resolve(),title,b.sha(path)) for key,(path,title) in sorted(plan.items()))
            return identity,b._source_snapshot(source),inputs

        def encrypt(progress,_):
            return workflow.encrypt(source,plan,progress,slot,prepared)

        self.submit(Request("Encrypt workspace saves","encrypt",encrypt,target))

    def transfer(self):
        if (self.busy or self.monitoring or self.shuttle_busy or self.transfer_queue.pending
                or not self.job or not self.cached):
            return
        if not ((self.link and self.link.ready) or self.wait_for_garlic()):
            return
        job=self.job
        plan={k:(Path(a.get().strip().strip('"')),t.get()) for k,(a,t,_) in self.rows.items() if a.get().strip()}
        bad=workflow.changed(job,plan)
        if bad:
            for key in bad:self.changed(key)
            self.info.configure(text="Input changed on disk. Encrypt the changed rows before sending.")
            return
        operation="Use the verified encrypted files. No new encryption."
        titles="\n".join(f"{k}    {t.get()}" for k,(a,t,_) in self.rows.items() if a.get().strip())
        if not messagebox.askyesno(f"Replace PS5 session on {b.target_name()}?",
            f"Base {self.source.name}   /   PPSA01547\n{titles}\n\n{operation} "
            "Shuttle will send the WHOLE base session, including unchanged slots and settings. This can overwrite newer console progress. "
            "Keep a current backup. "+("Queue this send?" if self.wait_for_garlic() else "Start now?"),
            default="no",icon="warning"): return

        def target():
            b.require(not workflow.changed(job,plan),"The queued inputs changed.")
            return b.sha(job/"plan.json"),b.sha(job/"sealed.json")

        self.submit(Request("Send workspace session to PS5","send",
                            lambda progress,_:workflow.send(job,plan,connection,progress),target))

    def run(self,fn,mode="prepare"):
        if self.busy or self.monitoring or (mode in SHUTTLE_MODES and self.shuttle_busy):
            return
        self.mode=mode
        if mode=="encrypt":
            self.cached=False
        self.busy=True
        if mode in TRANSFER_MODES:
            self.transfer_epoch+=1
            self.schedule_transfer_status(immediate=True)
        self.refresh()
        def work():
            try:
                with open(os.devnull,"w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                    result=fn(lambda msg:self.events.put(("status",msg)))
                self.events.put(("done",result))
            except (Exception,SystemExit) as exc:
                msg=str(exc) if isinstance(exc,b.Blocked) else type(exc).__name__+" · Check session files or service status."
                self.events.put(("error",msg))
        threading.Thread(target=work).start()

    def poll(self):
        while not self.events.empty():
            kind,data=self.events.get()
            if kind=="history_loaded":
                self.show_history_rows(*data)
                continue
            if kind=="history_compared":
                self.show_history_comparison(*data)
                continue
            if kind=="priority_status":
                self.show_priority_status(*data)
                continue
            if kind=="transfer_snapshot":
                self.transfer_read_running=False
                epoch,status=data
                if epoch == self.transfer_epoch:
                    self.transfer_status_epoch=None
                    if (isinstance(status,dict) and type(status.get("active")) is bool
                            and not str(status.get("line","")).startswith("Shuttle status unavailable")):
                        self.transfer_status_epoch=epoch
                    self.show_transfer_snapshot(status)
                    self.refresh()
                    self.schedule_transfer_status()
                else:
                    self.schedule_transfer_status(immediate=True)
                continue
            if kind=="transfer_cancel":
                self.transfer_cancel_running=False
                self.transfer_epoch+=1
                self.transfer_cancel_note.configure(text=data)
                self.transfer_cancel_note.grid()
                self.refresh()
                self.schedule_transfer_status(immediate=True)
                continue
            if kind=="slow_badge":
                self.apply_slow_badge(*data)
                continue
            if kind=="account_badge":
                self.garlic_login_running=False
                self.show_account_badge(data)
                self.garlic_login_timer=self.root.after(300000 if data[1] else 60000,self.start_garlic_login)
                continue
            if kind=="garlic_login_progress":
                self.show_account_detail(data)
                continue
            if kind=="garlic_login":
                self.garlic_login_running=False
                self.show_garlic_login(data)
                self.show_account_detail(data.get("error"))
                self.garlic_auto_sign_in_failed=bool(data.get("error"))
                self.read_priority_after_login(data)
                self.probe_garlic(fresh=True)
                self.garlic_login_timer=self.root.after(5000,self.read_garlic_login)
                if data.get("signedIn") is True and data.get("refused") is not True:
                    self.start_home_pairing()
                continue
            if kind=="garlic_login_state":
                self.garlic_login_reading=False
                data,available=data
                self.show_garlic_login(data,available=available)
                self.show_account_detail(None if available else "Local Shuttle status unavailable. Account and PS5 checks are separate.")
                missing=not available or data.get("signedIn") is not True or data.get("refused") is True
                if missing:
                    self.priority_ready=False
                if not missing:
                    self.garlic_auto_sign_in_failed=False
                if confirmed_signed_out(data,available) and not self.garlic_auto_sign_in_failed:
                    self.start_garlic_login()
                else:
                    if not missing and not self.priority_ready:
                        self.read_priority_after_login(data)
                    if not missing:
                        self.start_home_pairing()
                    self.garlic_login_timer=self.root.after(5000,self.read_garlic_login)
                continue
            if kind=="setup_refresh":
                self.garlic_login_reading=False
                self.setup_refreshing=False
                garlic,available,source,pairing=data
                if available:
                    self.show_garlic_login(garlic)
                    self.read_priority_after_login(garlic)
                else:
                    self.setup_can_sign_in=False
                    # Preserve the displayed identity, but require a fresh check for pairing.
                    self.account_check_current=False
                self.show_account_detail(None if available else "Local Shuttle status unavailable. Existing authorization was kept.")
                if pairing is not None and source==self.source and self.setup_idle():
                    self.console_observation=pairing
                    if pairing.state in ("offline","needs_pairing","saved"):
                        self.link=None
                        self.checked_source=None
                    self.setup_pairing_note=""
                self.refresh_pairing_status()
                self.refresh_console_instructions()
                self.garlic_login_timer=self.root.after(5000,self.read_garlic_login)
                continue
            if kind=="home_pairing":
                data,self.console_observation=data
                self.pairing_running=False
                self.console_pair_prompt=False
                self.busy=False
                self.mode=""
                if isinstance(data,str):
                    self.setup_pairing_note=data
                    self.link=None
                    self.checked_source=None
                    self.pairing_unavailable_source=self.source
                    self.pairing_attempted=not str(data).startswith("Waiting for your PS5")
                    if self.view=="home":
                        self.home_info.configure(text=data)
                else:
                    self.setup_pairing_note="" if data.paired else data.issue or ""
                    self.link=data
                    self.checked_source=self.source
                    self.pairing_unavailable_source=self.source if data.issue and not data.paired else None
                    self.missing_pairing_source=None if data.paired or data.issue else self.source
                    if data.issue and not data.paired:
                        self.link=None
                        self.checked_source=None
                    if self.view=="home":
                        self.home_info.configure(text="" if data.paired else (data.issue or ""))
                self.refresh()
                continue
            if kind=="garlic_health":
                self.health_probe_running=False
                if self.health_probe_again:
                    self.health_probe_again=False
                    self.probe_garlic()
                    continue
                self.transfer_queue.report(*data)
                state=self.transfer_queue.state
                label,color={"online":("API responding",STATUS_GOOD),"offline":("Unavailable",STATUS_BAD),
                             "busy":("Busy",STATUS_WARN),"unknown":("Unknown",STATUS_NEUTRAL)}[state]
                self.garlic_light.itemconfigure(self.light_dot,fill=color)
                self.garlic_label.configure(text="Garlic service · "+label,foreground=color)
                self.garlic_detail.configure(text="" if getattr(self,"runtime_missing",False) else self.transfer_queue.detail)
                self.refresh()
                continue
            if kind=="queue_inputs":
                request,snapshot,verified=data
                if verified:
                    self.transfer_queue.prepare(request,snapshot)
                elif self.transfer_queue.cancel(request):
                    self.show_queue_status(f"Queue cancelled · {request.label} · Review the selected files.")
                    self.schedule_garlic()
                self.refresh()
                continue
            if kind=="home_summary":
                epoch,data=data
                if epoch!=self.home_summary_epoch:
                    continue
                self.summary_pending=False
                self.summary=data
                self.update_slot_summary()
                for action,label in self.home_details.items():
                    label.configure(text=data.get("batch" if action=="send" else action,"Local status unavailable."))
                self.refresh()
                continue
            if kind=="prepared":
                self.job=data
                for k,(a,_,_) in self.rows.items():
                    if a.get().strip():self.mark(k,"Pending")
                self.refresh()
                continue
            if kind=="slot":
                self.mark(*data)
                continue
            if kind=="monitor":
                self.monitoring=False
                self.root.after(12000,self.monitor)
                source,status=data
                if self.view!="workspace" or self.busy or source!=self.source:
                    self.refresh()
                    continue
                if isinstance(status,str):
                    self.observe_failed_console_check(status)
                    self.link=None
                    self.pairing_unavailable_source=source
                    self.linktext.configure(text=status+"   ·   Auto-detecting",foreground="#ffce80")
                else:
                    self.console_observation=self.observe_checked_console(status)
                    self.display_connection(status)
                self.refresh()
                continue
            if kind=="status":
                if self.pairing_running or (self.busy and self.mode=="check"):
                    self.console_pair_prompt=data==connection.PAIR_WAIT
                    self.refresh_console_instructions()
                    if self.console_pair_prompt:
                        if self.view=="home":
                            self.home_info.configure(text="")
                        elif self.view=="workspace":
                            self.info.configure(text="")
                        continue
                if self.pairing_running and self.view=="home":
                    self.home_info.configure(text=data)
                    continue
                if isinstance(data,tuple) and data and data[0]=="download_accounts":
                    self.show_download_accounts(*data[1:])
                    continue
                if isinstance(data,tuple) and data and data[0]=="download_selected":
                    account,saved=data[1:]
                    self.download_picker=None
                    self.download_users={}
                    self.download_from.set(account["name"])
                    self.download_from_box.configure(values=(account["name"],))
                    self.download_switch.set(not saved)
                    self.download_preference_loaded=True
                    self.refresh_download_profile_controls()
                    self.home_info.configure(text="Downloading from "+account["name"]+"…")
                    continue
                if data in (b.DOWNLOAD_STAGES["downloading"],b.DOWNLOAD_STAGES["decrypting"]) and self.mode=="quick-download":
                    self.handshake.reset()
                if data==b.LIST_WAIT and self.mode=="quick-download":
                    self.handshake.start()
                if data==b.RECEIPT and self.mode in TRANSFER_MODES:
                    self.handshake.confirm()
                    if self.mode=="quick-download" and self.home_info.cget("text")==b.LIST_WAIT:
                        self.home_info.configure(text="Reading PS5 save list · Key received")
                    continue
                if self.queued_run:
                    self.show_queue_status(f"{self.queued_run} · {data}")
                if self.mode.startswith("moses-"):
                    label=self.moses_info
                else:
                    label=self.home_info if self.mode.startswith("quick-") else self.single_info if self.mode.startswith("single-") else self.info
                label.configure(text=data)
                continue
            if kind=="cached":
                self.job=data
                self.cached=True
                self.mark_cached()
                self.refresh()
                continue
            self.busy=False
            self.console_pair_prompt=False
            completed_inbox=data if kind=="done" and isinstance(data,InboxCompletion) else None
            if completed_inbox is not None:
                data=completed_inbox.message
            if kind in ("done","error") and self.mode in TRANSFER_MODES:
                self.console_power_prompt=False
                self.handshake.finish()
                self.transfer_epoch+=1
                self.transfer_cancel_token=None
                self.schedule_transfer_status(immediate=True)
            elif completed_inbox is not None and self.mode=="quick-retry":
                self.transfer_epoch+=1
                self.schedule_transfer_status(immediate=True)
            if self.mode=="quick-download":
                self.download_picker=None
                self.download_users={}
                data=self.describe_download_result(kind,data)
                self.console_download_stopped=kind=="error" and self.missing_pairing_source!=self.source
            if kind=="error" and not (self.mode=="quick-download" and str(data).startswith("PS5 pairing needed.")) and self.mode in ("quick-download","quick-send","moses-send","encrypt","send","single-prepare","single-send"):
                self.transfer_queue.report("unknown","Checking Garlic after the action stopped…")
                self.garlic_label.configure(text="Garlic service · Checking…",foreground=STATUS_NEUTRAL)
                self.garlic_detail.configure(text="" if getattr(self,"runtime_missing",False) else self.transfer_queue.detail)
                self.probe_garlic(fresh=True)
            error_suffix=(" Shuttle still reports an active job." if self.engine_active
                          else " No automatic retry.")
            if self.queued_run:
                label=self.queued_run
                self.queued_run=None
                status="Finished" if kind=="done" else "Stopped"
                suffix="" if kind=="done" else f" · {data}{error_suffix}"
                self.show_queue_status(f"{status} · {label}{suffix}")
            if self.mode.startswith("single-"):
                self.finish_single(kind,data,error_suffix)
                self.refresh()
                continue
            if self.mode.startswith("moses-"):
                self.moses_progress.stop()
                self.moses_progress.pack_forget()
                if self.mode=="moses-load":
                    if kind=="done":
                        self.moses_data=data
                        self.moses_details.configure(text=data.get("moses","Moses session unavailable."))
                        self.display_moses_rows(data.get("moses_rows",[]))
                    else:
                        self.moses_details.configure(text="Moses session unavailable.")
                        self.moses_info.configure(text=data)
                else:
                    self.moses_data["can_restore"]=False
                    self.moses_info.configure(text=data if kind=="done" else data+error_suffix)
                    self.link=None
                    if self.workspace_loaded:
                        self.linktext.configure(text="PS5   ·   Check connection again",foreground="#ffce80")
                self.refresh()
                continue
            if self.mode.startswith("quick-"):
                self.home_progress.stop()
                self.home_progress.pack_forget()
                self.home_info.configure(text=data if kind=="done" else data+error_suffix)
                if self.mode=="quick-send":
                    self.link=None
                if completed_inbox is not None:
                    self.pending_slot_picker=completed_inbox.identity
                self.request_home_summary(fresh=completed_inbox is not None)
                self.refresh()
                continue
            if kind=="done" and self.mode=="check":
                self.console_observation=self.observe_checked_console(data)
                self.display_connection(data)
                self.info.configure(text="Previous transfer recorded. Verified files kept." if self.job and (self.job/"send.lock").exists() else
                                    "Encrypted batch ready. No re-encryption required." if self.cached else "Encrypt saves first. Connection is required only to send.")
            elif kind=="done":
                self.job=data
                self.cached=(data/"sealed.json").is_file()
                if self.cached and self.mode=="encrypt":
                    self.mark_cached()

            else:
                if self.active_slot:self.mark(self.active_slot,"Failed")
                if self.mode in ("check","send"):
                    self.link=None
                    if self.mode=="check":
                        self.pairing_unavailable_source=self.source
                        self.observe_failed_console_check(data)
                    self.linktext.configure(text="PS5   ·   Check connection again",foreground="#ffce80")
                self.info.configure(text=data+error_suffix)
                if self.mode=="send" and self.job and (self.job/"send.lock").exists():
                    messagebox.showwarning("Transfer uncertain","Check the console before doing anything else. This batch is locked.")
            self.refresh()
        self.dispatch_queue()
        self.maybe_show_slot_picker()
        self.refresh_setup()
        self.root.after(100,self.poll)


if __name__=="__main__":
    from lifetime import bind_process_lifetime

    try:
        bind_process_lifetime()
    except OSError as exc:
        messagebox.showerror("Whiteshark startup", f"Could not set up process cleanup.\n\n{exc}",parent=startup_root)
        startup_root.destroy()
        raise SystemExit(1)
    root=startup_root
    if not check_startup_storage(root,connection.sh.data_dir):
        root.destroy()
        raise SystemExit(1)
    Window(root,args=sys.argv[1:])
    root.deiconify()
    root.mainloop()
