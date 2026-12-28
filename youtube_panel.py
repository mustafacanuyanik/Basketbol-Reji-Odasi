"""YouTube için kullanıcı onayı, hesap yönetimi ve aktarım durumu."""
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
import threading,webbrowser,queue
import jobs as j
import tube

class YouTubePanel:
    def __init__(self,app,frame,label,btn,colors):
        self.app=app
        self.frame=frame
        self.messages=queue.Queue()
        self.linking=False
        self.auto=tk.BooleanVar(value=False)
        self.privacy=tk.StringVar(value='Seçin…')
        bg,panel,light,ink,sub,orange,green=colors
        self.colors=colors
        top=tk.Frame(frame,bg=panel,padx=17,pady=11);top.pack(fill='x')
        mark=tk.Canvas(top,width=43,height=34,bg=panel,highlightthickness=0)
        mark.pack(side='left',padx=(0,12))
        mark.create_polygon(8,3,35,3,41,3,41,10,41,24,41,31,35,31,8,31,2,31,2,24,2,10,2,3,smooth=True,fill='#ff3838')
        mark.create_polygon(18,10,18,24,30,17,fill='white')
        acct=tk.Frame(top,bg=panel);acct.pack(side='left')
        label(acct,'YouTube  /  Kendi Google projeniz',11,ink,True).pack(anchor='w')
        self.account=label(acct,'',9,sub)
        self.account.pack(anchor='w')
        self.unlink=btn(top,'Bağlantıyı kaldır',self.forget)
        self.link=btn(top,'Google ile giriş yap',self.connect,True)
        self.studio=btn(top,'Studio’yu aç   ↗',self.open_studio)
        self.studio.pack(side='right',padx=(5,0))
        self.unlink.pack(side='right')
        self.link.pack(side='right',padx=5)
        btn(top,'Nasıl çalışır?',self.guide).pack(side='right',padx=(5,0))
        center=tk.Frame(frame,bg=bg);center.pack(fill='both',expand=True,pady=12)
        center.columnconfigure(0,weight=4,uniform='yt')
        center.columnconfigure(1,weight=6,uniform='yt')
        center.rowconfigure(0,weight=1)
        left=tk.Frame(center,bg=panel,padx=16,pady=13)
        left.grid(row=0,column=0,sticky='nsew',padx=(0,6))
        label(left,'BİRLEŞİK VİDEO',9,sub,True).pack(anchor='w')
        self.fileart=tk.Canvas(left,bg='#251c19',height=70,width=50,highlightthickness=0)
        self.fileart.pack(fill='both',expand=True,pady=(10,7))
        self.fileart.bind('<Configure>',self.court)
        self.filename=label(left,'',10,ink,True)
        self.filename.pack(fill='x')
        self.filesize=label(left,'',9,sub)
        self.filesize.pack(fill='x')
        self.copyfile=btn(left,'Dosya yolunu kopyala',self.copy_path)
        self.copyfile.pack(fill='x',pady=(9,0))
        box=tk.Frame(center,bg=panel,padx=16,pady=13)
        box.grid(row=0,column=1,sticky='nsew',padx=(6,0))
        label(box,'VİDEO BİLGİLERİ',9,sub,True).pack(anchor='w')
        row=tk.Frame(box,bg=panel);row.pack(fill='x',pady=(9,4))
        label(row,'Başlık',10,ink,True).pack(side='left')
        self.combo=ttk.Combobox(row,textvariable=self.privacy,state='readonly',values=list(tube.PRIVACY),width=14)
        self.combo.pack(side='right')
        label(row,'Görünürlük',9,sub).pack(side='right',padx=(0,8))
        self.combo.bind('<<ComboboxSelected>>',lambda e:self.mode())
        self.title=tk.Entry(box,bg=bg,fg=ink,insertbackground=orange,font=('Segoe UI',11),bd=7,relief='flat')
        self.title.pack(fill='x')
        self.title.insert(0,'Basketbol maçı')
        label(box,'Açıklama',10,ink,True).pack(fill='x',pady=(8,4))
        self.desc=tk.Text(box,height=2,width=12,font=('Segoe UI',10),bg=bg,fg=ink,insertbackground=orange,bd=7,relief='flat',wrap='word')
        self.desc.pack(fill='both',expand=True)
        self.check=tk.Checkbutton(box,text='Birleştirme bitince YouTube’a yükle',variable=self.auto,
            command=self.mode,bg=panel,fg=ink,selectcolor=bg,activebackground=panel,activeforeground=ink,
            font=('Segoe UI',10,'bold'),cursor='hand2')
        self.check.pack(anchor='w',pady=(7,0))
        self.explain=label(box,'',9,sub,wraplength=int(app.root.winfo_fpixels('1i')*4.1),justify='left')
        self.explain.pack(anchor='w')
        line=tk.Frame(frame,bg=bg);line.pack(fill='x')
        self.manual=btn(line,'Yükle / sürdür',self.upload,True)
        self.pause=btn(line,'Duraklat',self.stop)
        self.cancel=btn(line,'İptal',self.cancel_pending)
        self.bar=ttk.Progressbar(frame,maximum=1,style='Match.Horizontal.TProgressbar')
        self.manual.pack(side='left')
        self.pause.pack(side='left',padx=6)
        self.cancel.pack(side='left')
        self.tryout=btn(line,'5 sn gizli test',self.trial)
        self.tryout.pack(side='right')
        self.bar.pack(fill='x',pady=(9,4))
        self.info=label(frame,'',10,orange,True,wraplength=int(app.root.winfo_fpixels('1i')*7.7),justify='left')
        self.info.pack(fill='x')
        self.hint=label(frame,'',9,sub,justify='left',wraplength=int(app.root.winfo_fpixels('1i')*7.7))
        self.hint.pack(fill='x',pady=(2,0))
        self.copied=0
        self.mode()
        self.refresh()
    def court(self,e):
        c=self.fileart
        c.delete('all')
        w,h=e.width,e.height
        for i in range(0,w,14):
            c.create_line(i,0,i,h,fill='#32231c')
        color='#aa6136'
        x,y=w/2,h/2
        r=min(w*.12,h*.32)
        c.create_rectangle(8,8,w-8,h-8,outline=color,width=2)
        c.create_line(x,8,x,h-8,fill=color,width=2)
        c.create_oval(x-r,y-r,x+r,y+r,outline=color,width=2)
        for edge,d in [(8,1),(w-8,-1)]:
            c.create_rectangle(edge,y-r*.7,edge+d*r*1.35,y+r*.7,outline=color,width=2)
            c.create_arc(edge-2*r,y-2*r,edge+2*r,y+2*r,start=-90 if d==1 else 90,
                         extent=180,style='arc',outline=color,width=2)
        c.create_image(x,y,image=self.app.root.ball)
    def copy(self,value):
        if value.strip():
            self.frame.clipboard_clear()
            self.frame.clipboard_append(value)
            self.info.configure(text='Panoya kopyalandı.')
        else:self.info.configure(text='Önce metin girin.')
        self.copied=j.time.time()+2
    def copy_path(self):
        path=j.merged(self.app.cfg)
        if path.exists():self.copy(str(path))
    def mode(self):
        self.explain.configure(text={
            'Gizli':'Yalnızca siz ve izin verdiğiniz kişiler izleyebilir.',
            'Liste dışı':'Bağlantıyı alan herkes izleyebilir ve paylaşabilir.',
            'Herkese açık':'Video yayınlanır ve herkes tarafından bulunabilir.'
        }.get(self.privacy.get(),'Her yeni yükleme için görünürlüğü seçin. Deneme için Gizli seçin.'))
    def trial(self):
        try:
            if self.linking or tube.active() or j.busy() or not tube.AUTH.exists():return
            selection=tube.PRIVACY.get(self.privacy.get())
            if selection!='private':raise tube.UploadError('Deneme için Görünürlük menüsünden Gizli seçin.')
            tube.test_clip()
            if messagebox.askyesno('Gizli yükleme testi','Yalnızca 5 saniyelik sessiz deneme videosu Gizli olarak yüklensin mi? Maç dosyası gönderilmez.',default='no'):
                tube.private_test(selection)
                self.privacy.set('Seçin…');self.mode()
        except tube.UploadError as exc:messagebox.showerror('YouTube',str(exc))
        except Exception:messagebox.showerror('YouTube','Deneme başlatılamadı.')
    def guide(self):
        bg,panel,light,ink,sub,orange,green=self.colors
        win=tk.Toplevel(self.app.root)
        win.withdraw()
        win.title('YouTube yüklemesi nasıl çalışır?')
        win.configure(bg=bg)
        win.transient(self.app.root)
        scale=max(1,win.winfo_fpixels('1i')/96)
        card=tk.Frame(win,bg=panel,padx=22,pady=16)
        card.pack(fill='both',expand=True,padx=12,pady=12)
        def line(text,size=10,color=sub,bold=False,top=3):
            tk.Label(card,text=text,wraplength=round(475*scale),justify='left',anchor='w',
                     font=('Segoe UI',size,'bold' if bold else 'normal'),bg=panel,fg=color).pack(fill='x',pady=(top,0))
        line('Maç bittiğinde yükleme başlasın',14,ink,True)
        line('1    Kanalınızı bağlayın',11,orange,True,12)
        line('Kılavuz ile kendi Google Cloud projenizi oluşturun. İlk girişte masaüstü OAuth JSON dosyanızı seçin. Tarayıcıda doğru YouTube kanalını seçip yükleme izni verin. Giriş yapmak hiçbir video göndermez.')
        line('2    Bu maç için onay verin',11,orange,True,10)
        line('Dosyalar’da iki veya daha fazla kaydı sıralayın. Burada başlığı yazıp görünürlüğü seçip otomatik yüklemeyi işaretleyin. Başlat’a bastığınızda dosyaları ve görünürlüğü onaylayın.')
        line('3    Bilgisayar açık kalsın',11,orange,True,10)
        line('Birleşik video doğrulandıktan sonra doğrudan YouTube’a gider. Uyku Yok açıkken pencereyi kapatabilirsiniz. Eski videolar otomatik gönderilmez. Herkese açık seçimi videoyu yayınlar.')
        line('Bağlantı kesilirse',11,ink,True,10)
        line('Uygulama yeniden dener. Gerekirse Yükle / sürdür ile devam edin. Yerel video korunur. Google test izni 7 gün sonra sona erebilir. Uzun bir işten önce gerekirse yeniden giriş yapın.')
        line('Kimlik bilgileri bu Windows hesabında şifrelenir. Yükleme internet kotanızı kullanır. Ek sunucu gerekmez.',9,green,False,10)
        tk.Button(card,text='Anladım',bg=orange,fg=bg,relief='flat',bd=0,padx=18,pady=6,
                  font=('Segoe UI',10,'bold'),command=win.destroy).pack(anchor='e',pady=(12,0))
        win.bind('<Escape>',lambda e:win.destroy())
        win.update_idletasks()
        x=self.app.root.winfo_rootx()+(self.app.root.winfo_width()-win.winfo_reqwidth())//2
        y=self.app.root.winfo_rooty()+(self.app.root.winfo_height()-win.winfo_reqheight())//2
        win.geometry(f'+{max(0,x)}+{max(0,y)}')
        win.deiconify()
        win.grab_set()
    def connect(self):
        if self.linking or tube.active() or j.busy():return
        if any(j.W.glob('yt-plan-*.bin')):
            messagebox.showinfo('YouTube','Önce bekleyen otomatik yükleme planını iptal edin.')
            return
        if tube.pending_sessions():
            messagebox.showinfo('Yarım yükleme','Önce Yükle / sürdür düğmesini kullanın. Eski izin sona erdiyse Studio’yu kontrol edin. Ardından bekleyen kaydı İptal ile kaldırıp yeniden bağlanın.')
            return
        if not tube.configured():
            start=j.Path.home()/'Downloads'
            path=filedialog.askopenfilename(parent=self.app.root,initialdir=str(start) if start.is_dir() else None,
                title='İlk kurulum • İndirdiğiniz Google masaüstü JSON dosyasını seçin',
                filetypes=[('Google OAuth','client_secret*.json'),('JSON','*.json')])
            if not path:return
            try:tube.configure(path)
            except tube.UploadError as e:
                messagebox.showerror('Google bağlantısı',str(e));return
            except Exception:
                messagebox.showerror('Google bağlantısı','Ayarlar kaydedilemedi. Dosyayı kontrol edin.');return
        self.linking=True
        self.link.configure(state='disabled')
        self.unlink.configure(state='disabled')
        self.manual.configure(state='disabled')
        self.auto.set(False);self.mode()
        def run():
            try:
                tube.connect()
                self.messages.put('Google bağlantısı hazır. Hiçbir video gönderilmedi.')
            except tube.UploadError as exc:self.messages.put(str(exc))
            except Exception:
                self.messages.put('Google girişini tamamlayamadık. İnterneti ve tarayıcıdaki izni kontrol edip yeniden deneyin.')
        threading.Thread(target=run,daemon=True).start()
    def forget(self):
        if self.linking or tube.active() or j.busy():return
        if messagebox.askyesno('Bağlantıyı kaldır','Yerel istemci ayarları, izin ve bekleyen yükleme kayıtları silinsin mi? Google izinlerini kaldırmak için hesap sayfası da açılacak.'):
            tube.disconnect()
            self.auto.set(False);self.mode()
            webbrowser.open('https://myaccount.google.com/connections')
    def metadata(self,auto):
        if self.linking:raise tube.UploadError('Önce Google girişini tamamlayın.')
        if not tube.AUTH.exists():raise tube.UploadError('Önce YouTube sekmesinden Google hesabınızı bağlayın.')
        if tube.active():raise tube.UploadError('Devam eden bir yükleme var.')
        c=self.app.cfg
        saved=None if auto else tube.pending_metadata(j.merged(c))
        if saved:
            privacy=next(k for k,v in tube.PRIVACY.items() if v==saved['status']['privacyStatus'])
            meta=saved
            self.auto.set(False)
            self.privacy.set(privacy)
            self.mode()
            self.title.delete(0,'end')
            self.title.insert(0,meta['snippet']['title'])
            self.desc.delete('1.0','end')
            self.desc.insert('1.0',meta['snippet']['description'])
        else:
            privacy=self.privacy.get()
            if privacy not in tube.PRIVACY:
                self.app.page('YouTube')
                raise tube.UploadError('Görünürlüğü seçin. Gizli, Liste dışı veya Herkese açık.')
            meta=tube.metadata(self.title.get(),self.desc.get('1.0','end-1c'),tube.PRIVACY[privacy])
        order='\n'.join(j.Path(a['path']).name for a in c['join'])
        notice='Birleştirme tamamlandığında' if auto else 'Önceki başlık, açıklama ve görünürlükle kaldığı yerden' if saved else 'Şimdi'
        msg=f"{notice} seçili Google hesabına gönderilsin mi?\n\n{order}\n→ {j.merged(c).name}\n\nBaşlık  {meta['snippet']['title']}\nGörünürlük  {privacy}\n\nİçerik için gerekli haklara sahip olduğunuzdan emin olun. YouTube Hizmet Şartları geçerlidir."
        if privacy=='Herkese açık':msg+='\n\nDikkat! Video herkese açık olarak yayınlanacak.'
        elif privacy=='Liste dışı':msg+='\n\nBağlantıyı bilen herkes izleyebilir.'
        return meta if messagebox.askyesno('YouTube yükleme onayı',msg,default='no') else None
    def prepare(self):
        c=self.app.cfg
        plan=tube.planfile(c)
        if plan.exists() and not self.auto.get():
            visibility=tube.label_for(tube.read(plan)['meta'])
            choice=messagebox.askyesnocancel('Planlanmış yükleme',f'Görünürlük  {visibility}\nKayıtlı yükleme planıyla devam edilsin mi?\n\nEvet  •  Birleştirme sonunda yükle.\nHayır  •  Yalnızca bilgisayara kaydet.',default='cancel')
            if choice is None:return False
            if choice:return True
            plan.unlink()
        if not self.auto.get():return True
        if not tube.AUTH.exists():
            self.app.page('YouTube')
            raise tube.UploadError('Önce Google ile giriş yapın veya otomatik yüklemeyi kapatın.')
        if tube.renew_soon() and not messagebox.askyesno('Google iznini kontrol edin',
                'Test izni 7 gün sonra sona erebilir. Uzun bir maçtan önce yeniden giriş önerilir. Mevcut izinle devam edilsin mi?',default='no'):
            self.app.page('YouTube')
            return False
        if len(c['join'])<2 or j.merged(c).exists():raise tube.UploadError('Yeni bir birleştirme listesi seçin veya otomatik yüklemeyi kapatın.')
        meta=self.metadata(True)
        if not meta:return False
        tube.arm(c,meta)
        self.privacy.set('Seçin…')
        self.auto.set(False);self.mode()
        return True
    def upload(self):
        try:
            c=self.app.cfg
            if j.busy() or len(c['join'])<2 or not j.merged(c).is_file():raise tube.UploadError('Önce birleştirmenin tamamlanması gerekir.')
            meta=self.metadata(False)
            if meta:
                tube.launch(j.merged(c),meta)
                self.privacy.set('Seçin…');self.mode()
        except Exception as e:messagebox.showerror('YouTube',str(e) if isinstance(e,tube.UploadError) else 'Yükleme hazırlanamadı.')
    def stop(self):
        if tube.active():tube.STOP.touch()
        else:
            plan=tube.planfile(self.app.cfg)
            if plan.exists():plan.unlink()
    def cancel_pending(self):
        if self.linking or tube.active() or j.busy():return
        path=j.merged(self.app.cfg)
        if not messagebox.askyesno('Aktarımı iptal et','YouTube Studio’yu kontrol ettiniz mi? Bekleyen aktarım kaydı kaldırılır. Kullanılan kota geri verilmez. Videonuz bilgisayarda kalır.',default='no'):return
        self.linking=True
        def run():
            try:
                tube.cancel_pending(path)
                self.messages.put('Yerel video korundu. Studio üzerinden durumu kontrol edebilirsiniz.')
            except Exception:self.messages.put('İptal edilemedi. Hesabınızı ve bağlantınızı kontrol edin.')
        threading.Thread(target=run,daemon=True).start()
    def open_studio(self):
        vid=j.load(tube.STATUS,{}).get('id')
        url='https://studio.youtube.com/'
        if vid and tube.re.fullmatch('[a-zA-Z0-9_-]{11}',vid):url+=f'video/{vid}/edit'
        webbrowser.open(url)
    def refresh(self):
        if not self.messages.empty():
            self.linking=False
            messagebox.showinfo('YouTube',self.messages.get())
        active=tube.active();linked=tube.AUTH.exists()
        busy=j.busy()
        c=self.app.cfg
        planned=tube.planfile(c).exists()
        path=j.merged(c)
        try:size=path.stat().st_size if len(c['join'])>=2 else 0
        except OSError:size=0
        self.filename.configure(text=path.name if size else 'Birleşik video bekleniyor')
        self.filesize.configure(text=(f"{c['size']}    •    MP4    •    {size/1e9:.2f} GB" if size else 'Dosyalar sekmesinden kayıt seçin.'))
        self.copyfile.configure(state='normal' if size else 'disabled')
        pending=False
        if linked and not active and not busy and len(c['join'])>=2 and j.merged(c).exists():
            try:
                record=tube.session_file(j.stamp(j.merged(c)))
                pending=record.exists() and not tube.read(record).get('id')
            except Exception:pass
        self.account.configure(text='Tarayıcı izni bekleniyor…' if self.linking else 'Google bağlı' if linked else 'Google izni gerekiyor' if tube.configured() else 'İlk kurulum • Bir kez bağlayın')
        self.link.configure(text='Yeniden bağlan' if linked else 'Google ile giriş yap')
        busy=busy or self.linking
        self.combo.configure(state='disabled' if active or planned else 'readonly')
        for button,enabled in [(self.tryout,linked and not busy and not active and not planned),(self.cancel,pending and not busy),(self.link,not active and not busy and not planned),
            (self.unlink,(linked or tube.configured()) and not active and not busy),
            (self.manual,linked and not active and not busy and len(c['join'])>=2 and j.merged(c).exists()),
            (self.check,linked and not busy and not active and not planned),(self.pause,active or planned)]:
            button.configure(state='normal' if enabled else 'disabled')
        self.pause.configure(text='Planı iptal et' if planned and not active else 'Yüklemeyi duraklat')
        s=j.load(tube.STATUS,{})
        frac=s.get('pos',0)/max(1,s.get('total',1))
        visibility=''
        if planned:
            try:visibility=tube.label_for(tube.read(tube.planfile(c))['meta'])
            except Exception:visibility='Planı kontrol edin'
        text=f'Birleştirme sonrasında yükleme  •  {visibility}' if planned else s.get('phase','Otomatik yükleme nasıl başlar?' if not linked else 'Otomatik yükleme seçildi.' if self.auto.get() else 'Görünürlüğü seçin.')
        if s.get('total') and not planned:
            text+=f"   •   {s.get('name','')}   •   %{frac*100:.1f}"
            if active and s.get('speed'):text+=f"   •   {s['speed']*8/1e6:.1f} Mb/sn   •   Kalan {j.duration(s['remaining'])}"
        if self.copied<j.time.time():self.info.configure(text=text)
        self.bar['value']=0 if planned else frac
        if not linked:
            hint=('Google ile giriş yapın. İlk seferde kendi masaüstü OAuth JSON dosyanızı seçin ve tarayıcıda yükleme izni verin. '
                  'Daha önce tamamlanan maçlar kendiliğinden yüklenmez.' if not tube.configured() else
                  'Google ile giriş yapın ve doğru YouTube kanalını seçin. Giriş yapmak tek başına yükleme başlatmaz.')
        elif planned or active:hint='Bilgisayarı açık tutun. Sonucu YouTube Studio’da kontrol edebilirsiniz.' if planned else 'Bilgisayarı açık tutun. Aktarımı duraklatıp daha sonra sürdürebilirsiniz.'
        elif pending:hint='Yarım kalan aktarım için Yükle / sürdür düğmesini kullanın. İptal etmeden önce Studio’yu kontrol edin.'
        elif tube.renew_soon():hint='Google test izninizin süresi dolabilir. Uzun bir maçtan önce Yeniden bağlan düğmesini kullanın.'
        elif size:hint='Bu maç zaten birleşmiş. Yeni maç için Dosyalar’dan kayıtları seçin, görünürlüğü seçip otomatik yüklemeyi işaretleyin ve Başlat’a basın.'
        else:hint='Dosyalar’da maçın parçalarını sıralayın. Görünürlüğü seçip otomatik yüklemeyi işaretleyin ve Başlat’a basın. Onayınızdan sonra birleştirme bitince yükleme kendiliğinden başlar.'
        self.hint.configure(text=hint)
        self.frame.after(1500,self.refresh)
