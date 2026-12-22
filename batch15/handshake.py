"""Transfer receipt animation. Percentages describe the handshake, never file progress."""
import math
import tkinter as tk
from tkinter import ttk
from time import monotonic


class Handshake(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, height=48, width=1, highlightthickness=0,
                                borderwidth=0, bg="#152338")
        self.canvas.pack(fill="x")
        self.timer = None
        self.reset()
        self.canvas.bind("<Configure>", lambda event: self._draw())
        self.bind("<Destroy>", lambda event: self._stop())

    def _stop(self):
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.timer = None

    def _set(self, state):
        self._stop()
        self.state_name = state
        self.since = monotonic()
        self._tick()

    def reset(self):
        self._set("idle")

    def start(self):
        self._set("waiting")

    def confirm(self):
        if self.state_name != "confirmed":
            self._set("confirmed")

    def finish(self):
        if self.state_name == "waiting":
            self._set("unconfirmed")
        elif self.state_name == "confirmed":
            self.reset()

    def _tick(self):
        self.timer = None
        t = monotonic() - self.since
        self._draw()
        if self.state_name == "waiting" or (self.state_name == "confirmed" and t < 1.6):
            self.timer = self.after(40 if t < 3 else 66, self._tick)

    def _hands(self, gap, bounce):
        c = self.canvas
        left, right = 66-gap, 66+gap
        y = 24+bounce
        edge = "#552e28"

        def shape(origin, color, points, outline=edge):
            c.create_polygon([(origin+x, y+dy) for x,dy in points], fill=color, outline=outline)

        # Sleeves, shirt cuffs and brass buttons.
        for side, origin, color in ((-1,left,"#32d3c7"), (1,right,"#8ba4ff")):
            def sleeve(points, fill):
                shape(origin, fill, [(side*x,dy) for x,dy in points], "#101927")
            sleeve([(11,-7),(18,-10),(24,7),(15,10)], "#e2efff")
            sleeve([(17,-11),(27,-14),(33,5),(23,9)], color)
            x = origin + side*26
            c.create_oval(x-1,y+2,x+1,y+4,fill="#fff9ce",outline="")

        shape(right, "#dd945e", [(14,-7),(8,-6),(1,-9),(-5,-8),(-12,0),
                                  (-11,6),(-2,12),(7,8),(17,6)])
        shape(left, "#ffcb8b", [(-17,6),(-13,-7),(-8,-7),(-5,-10),(1,-8),
                                 (13,1),(14,4),(12,6),(10,6),(9,9),(6,9),
                                 (5,12),(2,12),(0,14),(-4,13),(-13,6)])
        for x,dy in [(10,6),(6,9),(2,12)]:
            c.create_line(left+x,y+dy,left+x-5,y+dy-4,fill="#ad6744",width=1)
        for i in range(3):
            x,dy = right-12+i*4,y+6+i*3
            c.create_line(x,dy,x+2,dy-3,fill=edge,width=6,capstyle="round")
            c.create_line(x,dy,x+2,dy-3,fill="#efab70",width=4,capstyle="round")
        shape(right, "#f5b579", [(13,-7),(8,-6),(3,-10),(-1,-10),(-8,-3),
                                  (-8,0),(-5,1),(1,-3),(5,-1),(10,-1)], "")
        c.create_line(right+12,y-7,right+8,y-6,right+3,y-10,right-1,y-10,
                      right-8,y-3,right-8,y,right-5,y+1,right+1,y-3,right+5,y-1,fill=edge)

    def _draw(self):
        c = self.canvas
        width = c.winfo_width()
        if width < 100:
            return
        c.delete("all")
        t = monotonic() - self.since
        state = self.state_name
        gap, bounce, fraction = 30, 0, 0
        text, color = "Handshake idle", "#a9bed5"
        if state == "waiting":
            text, color = "Waiting for keys", "#59e1d3"
            fraction = .5 * (1-(1-min(1,t/2.5))**3)
            gap = 30-10*fraction*2 + 2*math.sin(4*t)
        elif state == "confirmed":
            text, color = "Keys received", "#71efba"
            slide = 1-(1-min(1,t/.3))**3
            gap, fraction = 20*(1-slide), .5+.5*slide
            if .3 < t < 1:
                bounce = 3*math.sin((t-.3)*19)*(1-t)
        elif state == "unconfirmed":
            text, color = "Last receipt unknown", "#ffbe80"
        self._hands(gap,bounce)
        if state == "confirmed":
            for x,y,delay in [(41,9,.34),(65,8,.23),(90,10,.5),(80,38,.68)]:
                phase = (t-delay)/.76
                if 0 < phase < 1:
                    r = 8*math.sin(math.pi*phase)
                    c.create_polygon(x,y-r,x+2,y-2,x+r,y,x+2,y+2,x,y+r,
                                     x-2,y+2,x-r,y,x-2,y-2,fill="#ffdf73")
        c.create_text(135,24,anchor="w",text=text,fill=color,font=("Segoe UI",10,"bold"))
        start, end = 300, width-60
        if end <= start:
            return
        c.create_line(start,24,end,24,width=6,capstyle="round",fill="#334962")
        if fraction:
            limit = start+(end-start)*fraction
            c.create_line(start,24,limit,24,width=6,capstyle="round",fill=color)
            if state == "waiting":
                x = start+(limit-start)*((t*.8)%1)
                c.create_line(x,24,min(x+13,limit),24,width=4,capstyle="round",fill="#cafff9")
            c.create_text(width-12,24,anchor="e",text=f"{int(fraction*100)}%",
                          fill=color,font=("Segoe UI",10,"bold"))
