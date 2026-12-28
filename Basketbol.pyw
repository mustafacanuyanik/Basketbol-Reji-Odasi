"""Basketbol Reji Odası, yerel masaüstü uygulaması."""
from jobs import *
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import traceback
import webbrowser
from youtube_panel import YouTubePanel
APP_NAME='Basketbol Reji Odası'
BG='#101114'; PANEL='#1b1d22'; LIGHT='#292c33'; INK='#f6f6f8'; SUB='#b1b5c0'
ORANGE='#ff913e'; GREEN='#66dbb1'; SOFT='#353944'
def count(v):return f'{int(v):,}'.replace(',','.')
def ratio(v):return f'%{100*v:.1f}'.replace('.',',')
def label(parent,txt='',size=10,fg=INK,bold=False,**kw):
    return tk.Label(parent,text=txt,font=('Segoe UI',size,'bold' if bold else 'normal'),
                    bg=parent['bg'],fg=fg,anchor='w',bd=0,highlightthickness=0,**kw)
class Action(tk.Canvas):
    def __init__(self,parent,text,fn,primary=False):
        from tkinter import font
        self.font=font.Font(family='Segoe UI',size=10,weight='bold')
        self.opts=dict(text=text,bg=ORANGE if primary else LIGHT,fg=BG if primary else INK,
                       padx=14,pady=8,width=0,state='normal',disabledforeground='#87909f')
        self.fn=fn
        self.hover=False
        self.pressed=False
        super().__init__(parent,bg=parent['bg'],bd=0,highlightthickness=0,takefocus=1)
        self.bind('<Enter>',lambda e:self.highlight(True))
        self.bind('<Leave>',lambda e:self.highlight(False))
        self.bind('<Configure>',self.paint)
        self.bind('<FocusIn>',self.paint)
        self.bind('<FocusOut>',self.paint)
        self.bind('<ButtonPress-1>',lambda e:setattr(self,'pressed',True))
        self.bind('<ButtonRelease-1>',self.release)
        for key in ('<Return>','<space>'):self.bind(key,lambda e:self.invoke())
        self.configure()
    def release(self,event):
        pressed=self.pressed
        self.pressed=False
        if pressed and self.hover:self.invoke()
    def invoke(self):
        if self.opts['state']=='normal':return self.fn()
    def highlight(self,on):
        self.hover=on
        self.paint()
    def configure(self,**kw):
        if kw and all(self.opts.get(k)==v for k,v in kw.items()):return
        self.opts.update(kw)
        o=self.opts
        w=o['width']*self.font.measure('0') if o['width'] else self.font.measure(o['text'])
        super().configure(width=w+2*o['padx']+6,height=self.font.metrics('linespace')+2*o['pady']+4,
                          cursor='hand2' if o['state']=='normal' else '',takefocus=int(o['state']=='normal'))
        self.paint()
    def paint(self,event=None):
        o=self.opts
        self.delete('all')
        w,h=self.winfo_width(),self.winfo_height()
        if min(w,h)<5:return
        color,fg=o['bg'],o['fg']
        if o['state']!='normal':color,fg='#20232a','#858b96'
        elif self.hover:color='#ffac69' if color==ORANGE else '#343841'
        r=min(12,h//3)
        self.create_polygon(r,1,w-r,1,w-1,1,w-1,r,w-1,h-r,w-1,h-1,w-r,h-1,r,h-1,1,h-1,1,h-r,1,r,1,1,
                            smooth=True,fill=color,outline=ORANGE if self.tk.call('focus')==str(self) else color)
        self.create_text(w/2,h/2,text=o['text'],font=self.font,fill=fg)

def btn(parent,txt,fn,primary=False):
    return Action(parent,txt,fn,primary)

def branding(root,header,scale):
    import struct
    data=(BASE/'basketbol.ico').read_bytes()
    size=min([24,32,40,48,64],key=lambda x:abs(x-32*scale))
    for offset in range(6,6+16*struct.unpack_from('<H',data,4)[0],16):
        if data[offset]==size:
            length,pos=struct.unpack_from('<II',data,offset+8)
            root.ball=tk.PhotoImage(data=data[pos:pos+length],format='png')
            tk.Label(header,image=root.ball,bg=BG,bd=0).pack(side='left',padx=(0,10))
            break
    def dark():
        try:
            window=ctypes.windll.user32.GetParent(root.winfo_id())
            for attr,value in [(20,1),(35,0x141210)]:
                ctypes.windll.dwmapi.DwmSetWindowAttribute(window,attr,ctypes.byref(ctypes.c_int(value)),4)
        except OSError:pass
    root.after_idle(dark)

class App:
    def __init__(self,root):
        self.root=root
        self.cfg=config()
        self.locked=None
        self.pending=0
        self.laststate=None
        self.data=progress(self.cfg)
        self.widgets=[];self.pages={};self.tabs={};self.options={};self.lists={}
        root.title(f'{APP_NAME}   •   v{VERSION}')
        icon=str(BASE/'basketbol.ico')
        root.iconbitmap(default=icon)
        root.iconbitmap(icon)
        root.configure(bg=BG)
        scale=max(1,root.winfo_fpixels('1i')/96)
        root.minsize(round(830*scale),round(638*scale))
        root.geometry(f'{round(902*scale)}x{round(682*scale)}')
        style=ttk.Style()
        style.theme_use('clam')
        style.configure('Match.Horizontal.TProgressbar',background=ORANGE,troughcolor=SOFT,arrowsize=7,
                        bordercolor=PANEL,lightcolor=ORANGE,darkcolor=ORANGE,thickness=5)
        style.configure('TCombobox',fieldbackground=BG,foreground=INK,background=LIGHT,
                        arrowcolor=ORANGE,bordercolor=SOFT,lightcolor=LIGHT,darkcolor=LIGHT,padding=5)
        style.map('TCombobox',fieldbackground=[('readonly',BG),('disabled',PANEL)],
                  foreground=[('disabled',SUB),('readonly',INK)],selectbackground=[('readonly',BG)],
                  selectforeground=[('readonly',INK)],background=[('active',SOFT)])
        root.option_add('*TCombobox*Listbox.background',LIGHT)
        root.option_add('*TCombobox*Listbox.foreground',INK)
        root.option_add('*TCombobox*Listbox.selectBackground','#804324')
        style.configure('Match.Vertical.TScrollbar',troughcolor=BG,background=SOFT,arrowcolor=SUB,
                         bordercolor=BG,darkcolor=LIGHT,lightcolor=LIGHT)
        body=tk.Frame(root,bg=BG,padx=24,pady=17);body.pack(fill='both',expand=True)
        h=tk.Frame(body,bg=BG);h.pack(fill='x')
        branding(root,h,scale)
        label(h,APP_NAME,16,INK,True).pack(side='left')
        label(h,f'v{VERSION}',9,ORANGE,True).pack(side='left',padx=(10,0),pady=(7,0))
        self.sleep=btn(h,'',self.toggle);self.sleep.pack(side='right')
        self.sleep_label()
        self.perf=btn(h,'',self.toggle_perf)
        self.perf.pack(side='right',padx=8)
        self.perf_label()
        tabs=tk.Frame(body,bg=BG);tabs.pack(fill='x',pady=(14,7))
        tk.Frame(body,bg=LIGHT,height=1).pack(fill='x',pady=(0,12))
        self.badge=label(tabs,'',10,GREEN,True);self.badge.pack(side='right')
        self.bottom=tk.Frame(body,bg=BG);self.bottom.pack(side='bottom',fill='x',pady=(8,0))
        self.action=btn(self.bottom,'Devam et',self.act,True);self.action.pack(side='left')
        btn(self.bottom,'Çıktıları aç',lambda:os.startfile(OUT)).pack(side='left',padx=9)
        btn(self.bottom,'Kılavuz',lambda:os.startfile(BASE/'KULLANIM.txt')).pack(side='left')
        footer=tk.Frame(self.bottom,bg=BG)
        footer.pack(side='right',anchor='se')
        self.info=label(footer,'',9,SUB)
        self.info.pack(anchor='e',pady=(0,self.info.winfo_reqheight()))
        self.credit=tk.Frame(footer,bg=BG)
        self.credit.pack(anchor='e')
        label(self.credit,'Vibe coded with',9,SUB).pack(side='left')
        tk.Label(self.credit,text='♥',font=('Segoe UI Symbol',10),fg='#ff647c',
                 bg=BG,bd=0,padx=3,pady=0,highlightthickness=0).pack(side='left')
        label(self.credit,'by',9,SUB).pack(side='left')
        author=label(self.credit,'Mustafa Can Uyanık',9,INK,True,cursor='hand2',takefocus=True)
        author.pack(side='left',padx=(3,0))
        def open_profile(event):
            webbrowser.open_new_tab('https://github.com/mustafacanuyanik')
        for event in ('<Button-1>','<Return>','<space>'):
            author.bind(event,open_profile)
        for event in ('<Enter>','<FocusIn>'):
            author.bind(event,lambda e:author.configure(fg=ORANGE,font=('Segoe UI',9,'bold underline')))
        for event in ('<Leave>','<FocusOut>'):
            author.bind(event,lambda e:author.configure(fg=INK,font=('Segoe UI',9,'bold')))
        tk.Frame(body,bg=LIGHT,height=1).pack(side='bottom',fill='x',pady=(8,0))
        self.area=tk.Frame(body,bg=BG);self.area.pack(fill='both',expand=True)
        for t in ['İlerleme','Dosyalar','Ayarlar','YouTube']:
            self.tabs[t]=btn(tabs,t,lambda t=t:self.page(t))
            self.tabs[t].pack(side='left',padx=(0,5))
            self.pages[t]=tk.Frame(self.area,bg=BG)
        self.dashboard();self.files();self.settings();self.page('İlerleme')
        self.yt=YouTubePanel(self,self.pages['YouTube'],label,btn,(BG,PANEL,LIGHT,INK,SUB,ORANGE,GREEN))
        self.refresh()
    def page(self,t):
        for key,page in self.pages.items():
            page.pack_forget()
            self.tabs[key].configure(bg='#38271e' if t==key else BG,fg=ORANGE if t==key else SUB)
        self.pages[t].pack(fill='both',expand=True)
    def dashboard(self):
        p=self.pages['İlerleme']
        row=tk.Frame(p,bg=BG);row.pack(fill='x')
        self.metrics=[]
        for j,title in enumerate(['TAHMİNİ BİTİŞ','KALAN SÜRE','İŞLEM HIZI']):
            row.columnconfigure(j,weight=1,uniform='size')
            box=tk.Frame(row,bg=PANEL,padx=15,pady=12);box.grid(row=0,column=j,sticky='ew',padx=(0,8 if j<2 else 0))
            label(box,title,9,SUB,True).pack(fill='x')
            value=label(box,'—',17,INK if j==0 else INK,True);value.pack(fill='x',pady=(4,0))
            self.metrics.append(value)
        self.cards=[]
        for title in ['Oyuncu ve top takibi','Video kodlama','Birleştirme']:
            box=tk.Frame(p,bg=PANEL,padx=15,pady=7);box.pack(fill='both',expand=True,pady=(9,0))
            top=tk.Frame(box,bg=PANEL);top.pack(fill='x')
            label(top,f'0{len(self.cards)+1}   ',10,ORANGE,True).pack(side='left')
            cap=label(top,title,11,INK,True);cap.pack(side='left')
            pct=label(top,'',11,GREEN,True);pct.pack(side='right')
            bar=ttk.Progressbar(box,style='Match.Horizontal.TProgressbar',maximum=1)
            bar.pack(fill='x',pady=(5,5))
            line=label(box,'',9,SUB);line.pack(fill='x')
            detail=label(box,'',9,SUB)
            detail.pack(fill='x',pady=(3,0))
            self.cards.append((cap,pct,bar,line,detail))
        self.note=label(p,'',10,SUB,justify='left',wraplength=780)
        self.note.pack(fill='x',pady=(5,0))
    def files(self):
        p=self.pages['Dosyalar']
        for key,title,tip in [('analysis','Otomatik zoom','Her video ayrı kaydedilir. Yatay 16:9 ve sabit kare hızlı kaynaklar seçin.'),
                              ('join','Birleştirme sırası','İki listede de olan dosyaların düzenlenmiş sürümleri kullanılır. Birleştirme istemiyorsanız listeyi boş bırakın.')]:
            card=tk.Frame(p,bg=PANEL,padx=13,pady=10);card.pack(fill='both',expand=True,pady=(0,8))
            top=tk.Frame(card,bg=PANEL);top.pack(fill='x')
            label(top,title,11,INK,True).pack(side='left')
            actions=[('+ Dosya',lambda k=key:self.add(k)),('Çıkar',lambda k=key:self.remove(k)),('Temizle',lambda k=key:self.remove(k,True))]
            if key=='join':actions[1:1]=[('Zoom listesini ekle',self.from_auto),('↑',lambda:self.move(-1)),('↓',lambda:self.move(1))]
            for txt,fn in reversed(actions):
                b=btn(top,txt,fn);b.configure(pady=4,padx=9);b.pack(side='right',padx=(5,0));self.widgets.append(b)
            label(card,tip,9,SUB).pack(fill='x',pady=(5,6))
            grid=tk.Frame(card,bg=PANEL);grid.pack(fill='both',expand=True)
            lb=tk.Listbox(grid,selectmode='extended',exportselection=False,bg=BG,fg=INK,bd=0,highlightthickness=0,
                         selectbackground=SOFT,selectforeground=INK,font=('Segoe UI',10),height=3,activestyle='none')
            scroll=ttk.Scrollbar(grid,command=lb.yview,style='Match.Vertical.TScrollbar')
            lb.configure(yscrollcommand=scroll.set)
            scroll.pack(side='right',fill='y');lb.pack(side='left',fill='both',expand=True)
            lb.bind('<Double-Button-1>',lambda e,k=key:self.details(k))
            self.lists[key]=lb
        self.populate()
        label(p,'Dosya yolunu görmek için çift tıklayın. Değişiklikler otomatik kaydedilir.',9,SUB).pack(fill='x')
    def populate(self):
        c=self.cfg
        for key,lb in self.lists.items():
            lb.delete(0,'end')
            for j,a in enumerate(c[key]):
                typ=('   •   Zoom' if a in c['analysis'] else '   •   Orijinal') if key=='join' else ''
                lb.insert('end',f"  {j+1}.   {Path(a['path']).name}     {a['w']} × {a['h']}    {duration(a['seconds'])}{typ}")
    def details(self,key):
        sel=self.lists[key].curselection()
        if sel:messagebox.showinfo('Kaynak',self.cfg[key][sel[0]]['path'])
    def add(self,k):
        files=filedialog.askopenfilenames(title='Video seçin',filetypes=[('Video','*.mp4 *.m4v *.mov *.mkv *.avi *.mts *.m2ts'),('Tüm dosyalar','*.*')])
        if not files:return
        try:
            selection=[meta(f) for f in files]
            if k=='analysis':validate(dict(self.cfg,analysis=selection,join=[]))
            for a in selection:
                if a not in self.cfg[k]:self.cfg[k].append(a)
            self.change()
        except Exception as e:messagebox.showerror('Video seçilemedi',str(e))
    def remove(self,k,all_items=False):
        if all_items:self.cfg[k].clear()
        else:
            for j in reversed(self.lists[k].curselection()):self.cfg[k].pop(j)
        self.change()
    def from_auto(self):
        for a in self.cfg['analysis']:
            if a not in self.cfg['join']:self.cfg['join'].append(a)
        self.change()
    def move(self,d):
        lb=self.lists['join'];l=self.cfg['join'];sel=lb.curselection()
        if not sel or sel[0]+d<0 or sel[-1]+d>=len(l):return
        for i in (sel if d<0 else reversed(sel)):l[i],l[i+d]=l[i+d],l[i]
        self.change()
        for i in sel:lb.selection_set(i+d)
        lb.see(sel[0]+d)
    def settings(self):
        p=self.pages['Ayarlar']
        for key,title,vals,tip in [
            ('zoom','Auto Zoom',[(1.5,'1,5×'),(2.,'2×'),(2.5,'2,5×')],'En yüksek yakınlaştırmayı belirler. Oyun yayıldığında kadraj genişler.'),
            ('size','Çözünürlük',[('4K','4K • 2160p'),('2K','2K • 1440p'),('FHD','FHD • 1080p')],'4K 3840×2160     /     2K 2560×1440     /     FHD 1920×1080'),
            ('cpu','Core Power  /  CPU',[(v,v) for v in CPU],'Takipte 3, 5 veya 8 işlemci iş parçacığı kullanır. Highest en yüksek işlemci yüküne izin verir.'),
            ('gpu','Core Power  /  GPU',[(v,v) for v in GPU],'Intel kodlamada eşzamanlı iş sayısı 1, 3 veya 6. Zoom kodlama hızı sırasıyla 10, 25 kare/sn veya sınırsız.'),
            ('engine','Video kodlayıcı',[('Otomatik','Otomatik'),('Intel','Intel Quick Sync'),('CPU','Yalnız CPU')],'Otomatik mod önce Intel GPU’yu dener. Oyuncu tespiti işlemcide yapılır.')]:
            box=tk.Frame(p,bg=PANEL,padx=14,pady=8);box.pack(fill='both',expand=True,pady=(0,7))
            row=tk.Frame(box,bg=PANEL);row.pack(fill='x')
            label(row,title,11,INK,True).pack(side='left')
            self.options[key]={}
            for val,text in reversed(vals):
                b=btn(row,text,lambda k=key,v=val:self.choose(k,v));b.configure(width=15,pady=5,padx=3)
                b.pack(side='right',padx=(5,0))
                self.widgets.append(b);self.options[key][val]=b
            label(box,tip,9,SUB).pack(fill='x',pady=(5,0))
        label(p,'Uyku Yok yalnızca işlem sırasında otomatik uykuyu önler. Kapak kapatma ayarını değiştirmez.',9,SUB).pack(fill='x')
        self.restyle()
    def restyle(self):
        for key,opts in self.options.items():
            for val,b in opts.items():
                chosen=val==self.cfg[key]
                b.configure(bg=ORANGE if chosen else LIGHT,fg=BG if chosen else INK,disabledforeground=BG if chosen else SUB)
    def choose(self,k,val):
        self.cfg[k]=val
        self.change()
    def change(self):
        save(CFG,self.cfg)
        self.data=progress(self.cfg)
        if not busy():
            self.data['phase']='done' if finished(self.cfg) else 'paused'
            report(self.cfg,self.data)
        self.populate();self.restyle()
        self.draw()
    def toggle(self):
        self.cfg['sleep']=not self.cfg['sleep']
        self.sleep_label();save(CFG,self.cfg)
    def toggle_perf(self):
        flag=W/'windows_normal'
        if flag.exists():flag.unlink()
        else:flag.touch()
        self.perf_label()
    def perf_label(self):
        enabled=not (W/'windows_normal').exists()
        self.perf.configure(text='Arka Plan Hızı   •   '+('Açık' if enabled else 'Kapalı'),
                            fg=GREEN if enabled else SUB)
    def sleep_label(self):
        on=self.cfg['sleep']
        self.sleep.configure(text='Uyku Yok   •   '+('Açık' if on else 'Kapalı'),fg=GREEN if on else SUB)
        if on:POWER.unlink(missing_ok=True)
        else:POWER.touch()
    def act(self):
        try:
            if busy():FLAG.touch()
            elif finished(self.cfg):os.startfile(result(self.cfg))
            else:
                validate(self.cfg)
                if not self.yt.prepare():return
                start(self.cfg);self.pending=time.time()+6
                self.page('İlerleme')
            self.draw()
        except Exception as e:messagebox.showerror('İşlem başlatılamadı',str(e))

    def draw(self):
        c=self.cfg
        running=busy()
        self.perf_label()
        if running:self.pending=0
        pending=time.time()<self.pending
        locked=running or pending
        paused=FLAG.exists()
        if self.locked!=locked:
            for b in self.widgets:b.configure(state='disabled' if locked else 'normal')
            if self.locked and not locked:self.data=progress(c)
            self.locked=locked
        state=load(STATE,{})
        if state.get('job')!=jobid(c):state={}
        s=state if running and state else self.data
        error=state.get('error','')
        n=sum(a['n'] for a in c['analysis'])
        values=[sum(s['analysis']),sum(s['render']),s['join']]
        done=finished(c)
        if done:values=[n,n,1]
        if locked:
            phase=s['phase']
            title={'analysis':'Oyuncu ve top takibi','render':'Video kodlanıyor','mux':'Ses ekleniyor','join':'Birleştiriliyor','done':'Tamamlandı'}.get(phase,'Başlatılıyor')
            button='Duraklat'
            if paused:title='Kayıt noktası bekleniyor';button='Kaydediliyor'
        elif done:title='Tamamlandı';button='Videoyu aç'
        elif error:title='İşlem durdu';button='Yeniden dene'
        elif sum(values[:2])>0:title='Duraklatıldı';button='Devam et'
        else:title='Hazır';button='Başlat'
        self.badge.configure(text=title,fg=ORANGE if error or (not running and not done) else GREEN)
        self.action.configure(text=button,state='disabled' if pending or (running and paused) else 'normal')
        self.info.configure(text=f"{c['size']}   •   {str('%g'%c['zoom']).replace('.',',')}×   •   CPU {c['cpu']}   /   GPU {c['gpu']}")
        secs,rough=estimate(c,s)
        valid=bool((c['analysis'] or len(c['join'])>=2) and len(c['join'])!=1)
        finish=dt.datetime.fromtimestamp(time.time()+secs).strftime('%d.%m  %H:%M')
        self.metrics[0].configure(text=(('≈ ' if rough or not running else '')+finish) if valid and not done else '—')
        self.metrics[1].configure(text=duration(secs) if valid and not done else '00:00:00' if done else '—')
        speed=s.get('fps',0)
        rate=f'{speed:.1f} kare/sn' if speed else 'Ölçülüyor'
        if s['phase']=='join' and s.get('join_speed'):rate=f"{s['join_speed']:.1f}×"
        self.metrics[2].configure(text=rate.replace('.',',') if running else '—')
        for j,(cap,pct,bar,line,detail) in enumerate(self.cards):
            total=n if j<2 else int(bool(c['join']))
            value=min(1,values[j]/total) if total else 0
            pct.configure(text=ratio(value) if total else 'Kapalı')
            bar['value']=value
            if j==1:cap.configure(text='Video kodlama   /   '+c['size'])
            if j<2:
                active=running and s['phase']==['analysis','render'][j]
                details=f"{count(values[j])} / {count(n)} kare"
                if active:details+='    •    '+s['name']+'    •    '+s.get('device','')
                perfile='      '.join(Path(a['path']).name+'  '+ratio(v/a['n']) for a,v in zip(c['analysis'],s[['analysis','render'][j]]))
                detail.configure(text=perfile[:100]+('…' if len(perfile)>100 else ''))
                if not n:details='Otomatik zoom için dosya seçilmedi.'
            else:
                details='   →   '.join(Path(a['path']).name for a in c['join']) or 'Birleştirme listesi boş. Dosyalar ayrı kaydedilir.'
                detail.configure(text=(f"{len(c['join'])} video    •    "+duration(sum(t['seconds'] for t in c['join']))) if c['join'] else '')
                if running and s['phase']=='join':details=s.get('device','')+'    •    '+details
            line.configure(text=details[:100]+('…' if len(details)>100 else ''))
        if pending:note='İşlem başlatılıyor…'
        elif done:note='Çıktılar doğrulandı. Videoları çıktı klasöründe bulabilirsiniz.'
        elif running and paused:note='Kaydediliyor. Kodlama sırasında mevcut parçanın bitmesini bekleyin.'
        elif error and not running:note=error[:155]+'   •   work/full/v2.log'
        elif not valid:note='Dosyalar sekmesinde otomatik zoom için en az bir video veya birleştirme için en az iki video seçin.'
        elif running:
            note='Tahmin, son işlem hızına göre güncellenir. Pencereyi kapatsanız da işlem sürer.'
            if rough:note='Ölçülmeyen aşamalar için yaklaşık hız kullanılıyor. Tahmin işlem ilerledikçe güncellenir.'
            if time.time()-s['at']>45:note='Yeni kare verisi bekleniyor. Son güncelleme '+str(int(time.time()-s['at']))+' saniye önce.'
        else:note='Tahmini bitiş, şimdi başlayacağınız varsayılarak hesaplanır. Hız değiştikçe süre güncellenir.'
        perf=load(W/'performans.json',{})
        if running and perf.get('error') and perf.get('enabled') and not paused:
            note='Windows arka plan hız isteğini uygulayamadı. '+perf['error'][:90]
        self.note.configure(text=note,fg=ORANGE if error and not running else SUB)
    def refresh(self):
        try:
            current=load(CFG)
            if current and current!=self.cfg:
                self.cfg=current;self.data=progress(current)
                self.populate();self.restyle();self.sleep_label()
            self.draw()
        except Exception:
            (W/'window.err').write_text(traceback.format_exc(),encoding='utf8')
        self.root.after(1000,self.refresh)
def main():
    try:ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:pass
    if '--start' in sys.argv:
        start(config())
        return
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('Basketbol.RejiOdasi.Desktop')
    root=tk.Tk()
    if '--test' in sys.argv:root.withdraw()
    app=App(root)
    if '--test' in sys.argv:
        for page in app.pages:app.page(page);root.update_idletasks();app.draw()
        root.destroy()
    else:root.mainloop()
if __name__=='__main__':
    try:main()
    except Exception:
        err=traceback.format_exc()
        (W/'window.err').write_text(err,encoding='utf8')
        if '--test' in sys.argv or '--start' in sys.argv:raise
        ctypes.windll.user32.MessageBoxW(None,err,APP_NAME,16)
