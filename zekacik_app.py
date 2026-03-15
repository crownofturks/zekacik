import customtkinter as ctk
import time
from groq import Groq
from gtts import gTTS
import pygame
import os
import threading
import json
import uuid
import webbrowser
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk

# ===============================
# 1. AYARLAR VE GÜVENLİK SİSTEMİ
# ===============================
SETTINGS_FILE = "ayarlar.json"
CHATS_FOLDER = "zekacik_sohbetler"

if not os.path.exists(CHATS_FOLDER): 
    os.makedirs(CHATS_FOLDER)

def ayar_kaydet(yeni_config):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(yeni_config, f, ensure_ascii=False)

def ayar_yukle():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except: pass
    return {"api_key": "", "user_name": "Kullanıcı", "tema": "dark"}

config = ayar_yukle()
pygame.mixer.init()
current_chat_id = str(uuid.uuid4())
messages_history = []

# ===============================
# 2. API ANAHTARI SORGULAMA EKRANI
# ===============================
def api_kurulum_ekrani():
    kurulum = ctk.CTk()
    kurulum.title("Z-Bot Kurulum Paneli")
    kurulum.geometry("450x400")
    ctk.set_appearance_mode("dark")

    # İkon Denemesi
    try:
        raw_img = Image.open("zekacik_icon.png")
        icon_img = ctk.CTkImage(light_image=raw_img, dark_image=raw_img, size=(100, 100))
        ctk.CTkLabel(kurulum, text="", image=icon_img).pack(pady=20)
    except:
        ctk.CTkLabel(kurulum, text="🤖", font=("Arial", 50)).pack(pady=20)

    ctk.CTkLabel(kurulum, text="Hoş Geldin! Başlamak için\nGroq API Anahtarını Girer misin?", 
                 font=("Arial", 16, "bold")).pack(pady=10)
    
    entry = ctk.CTkEntry(kurulum, placeholder_text="gsk_...", width=320, height=40)
    entry.pack(pady=10)

    def anahtar_al_link():
        webbrowser.open("https://console.groq.com/keys")

    ctk.CTkButton(kurulum, text="Anahtarım Yok (Ücretsiz Al)", fg_color="transparent", 
                 text_color="#3498db", command=anahtar_al_link).pack()

    def tamamla():
        key = entry.get().strip()
        if key.startswith("gsk_"):
            config["api_key"] = key
            ayar_kaydet(config)
            kurulum.destroy()
        else:
            messagebox.showerror("Hata", "Lütfen geçerli bir Groq API anahtarı girin!")

    ctk.CTkButton(kurulum, text="Z-Bot'u Başlat 🚀", fg_color="#2ecc71", hover_color="#27ae60",
                 height=45, width=200, command=tamamla).pack(pady=30)
    
    kurulum.mainloop()

# Anahtar yoksa kurulumu aç
if not config.get("api_key"):
    api_kurulum_ekrani()
    # Kurulumdan sonra ayarları tekrar yükle
    config = ayar_yukle()
    if not config.get("api_key"): # Eğer hala yoksa kapat
        exit()

# API Bağlantısını Kur
client = Groq(api_key=config["api_key"])

# ===============================
# 3. ANA FONKSİYONLAR
# ===============================

def seslendir(metin):
    if ses_anahtari.get() == 0: return
    def play():
        try:
            tts = gTTS(text=metin[:300], lang='tr')
            filename = f"ses_{int(time.time())}.mp3"
            tts.save(filename)
            pygame.mixer.music.load(filename)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy(): continue
            pygame.mixer.music.unload()
            if os.path.exists(filename): os.remove(filename)
        except: pass
    threading.Thread(target=play, daemon=True).start()

def sohbetleri_listele(filtre=""):
    for widget in sidebar_scroll.winfo_children(): widget.destroy()
    files = sorted(os.listdir(CHATS_FOLDER), key=lambda x: os.path.getmtime(os.path.join(CHATS_FOLDER, x)), reverse=True)
    for file in files:
        if file.endswith(".json"):
            chat_id = file.replace(".json", "")
            with open(os.path.join(CHATS_FOLDER, file), "r", encoding="utf-8") as f:
                data = json.load(f)
                baslik = data.get("baslik", "Yeni Konu")
            if filtre.lower() in baslik.lower():
                item = ctk.CTkFrame(sidebar_scroll, fg_color="transparent")
                item.pack(fill="x", padx=2, pady=2)
                ctk.CTkButton(item, text=f"💬 {baslik}", fg_color="transparent", anchor="w", width=160, 
                               command=lambda cid=chat_id: sohbet_yukle(cid)).pack(side="left", fill="x", expand=True)
                ctk.CTkButton(item, text="✕", fg_color="transparent", text_color="#e74c3c", width=25, 
                               command=lambda cid=chat_id: sohbet_sil(cid)).pack(side="right")

def sohbet_yukle(chat_id):
    global current_chat_id, messages_history
    current_chat_id = chat_id
    with open(os.path.join(CHATS_FOLDER, f"{chat_id}.json"), "r", encoding="utf-8") as f:
        data = json.load(f)
        messages_history = data.get("messages", [])
    sohbet_alani.configure(state="normal")
    sohbet_alani.delete("1.0", "end")
    for m in messages_history:
        kim = config["user_name"] if m["role"] == "user" else "Z-Bot"
        renk = "#3498db" if m["role"] == "user" else "#2ecc71"
        mesaj_ekle(kim, m["content"], renk)
    sohbet_alani.configure(state="disabled")

def mesaj_ekle(kim, mesaj, renk):
    sohbet_alani.configure(state="normal")
    tag = f"tag_{int(time.time()*1000)}"
    sohbet_alani.insert("end", f"{kim}: {mesaj}\n\n", tag)
    sohbet_alani.tag_config(tag, foreground=renk)
    sohbet_alani.see("end")
    sohbet_alani.configure(state="disabled")

def gonder():
    global messages_history
    soru = giris_kutusu.get().strip()
    if not soru: return
    
    if soru == "/temizle":
        yeni_sohbet(); giris_kutusu.delete(0, "end"); return
    elif soru.startswith("/google "):
        webbrowser.open(f"https://www.google.com/search?q={soru[8:]}")
        mesaj_ekle("Sistem", "Google araması başlatıldı... 🔍", "orange")
        giris_kutusu.delete(0, "end"); return

    mesaj_ekle(config["user_name"], soru, "#3498db")
    giris_kutusu.delete(0, "end")
    durum_label.configure(text="Z-Bot analiz ediyor... ⚙️")
    
    def islem():
        try:
            sys_msg = f"Sen Z-Bot adında zeki bir asistansın. Kullanıcı adın {config['user_name']}."
            chat_completion = client.chat.completions.create(
                messages=[{"role": "system", "content": sys_msg}] + messages_history + [{"role": "user", "content": soru}],
                model="llama-3.3-70b-versatile"
            )
            cevap = chat_completion.choices[0].message.content
            messages_history.append({"role": "user", "content": soru})
            messages_history.append({"role": "assistant", "content": cevap})
            
            baslik = soru[:15] + "..." if len(messages_history) <= 2 else None
            with open(os.path.join(CHATS_FOLDER, f"{current_chat_id}.json"), "w", encoding="utf-8") as f:
                json.dump({"baslik": baslik or "Yeni Konu", "messages": messages_history}, f, ensure_ascii=False)

            app.after(0, lambda: mesaj_ekle("Z-Bot", cevap, "#2ecc71"))
            app.after(0, lambda: seslendir(cevap))
            app.after(0, lambda: durum_label.configure(text="Z-Bot Çevrimiçi 🌐"))
            app.after(0, sohbetleri_listele)
        except Exception as e:
            app.after(0, lambda: mesaj_ekle("Hata", f"API Sorunu: {e}", "red"))
    threading.Thread(target=islem, daemon=True).start()

def yeni_sohbet():
    global current_chat_id, messages_history
    current_chat_id = str(uuid.uuid4())
    messages_history = []
    sohbet_alani.configure(state="normal")
    sohbet_alani.delete("1.0", "end")
    sohbet_alani.insert("end", f"Z-Bot: Hoş geldin {config['user_name']}! Zekamı senin için kullanmaya hazırım. 🤖\n\n")
    sohbet_alani.configure(state="disabled")

def sohbet_sil(chat_id):
    if messagebox.askyesno("Onay", "Bu sohbeti silmek istediğine emin misin?"):
        yolu = os.path.join(CHATS_FOLDER, f"{chat_id}.json")
        if os.path.exists(yolu): os.remove(yolu)
        if current_chat_id == chat_id: yeni_sohbet()
        sohbetleri_listele()

# ===============================
# 4. ANA ARAYÜZ (Z-BOT FINAL)
# ===============================
app = ctk.CTk()
app.title("Zekacık v1.0 ")
app.geometry("1250x900")
ctk.set_appearance_mode("dark")

sidebar = ctk.CTkFrame(app, width=280, corner_radius=0)
sidebar.pack(side="left", fill="y")

try:
    img_data = Image.open("zekacik_icon.png")
    zbot_icon = ctk.CTkImage(light_image=img_data, dark_image=img_data, size=(120, 120))
    ctk.CTkLabel(sidebar, text="", image=zbot_icon).pack(pady=(25, 10))
except:
    ctk.CTkLabel(sidebar, text="Z-BOT 🤖", font=("Arial", 28, "bold")).pack(pady=25)

ctk.CTkLabel(sidebar, text="Zekacık İş İstasyonu", font=("Arial", 14, "italic"), text_color="#2ecc71").pack(pady=(0, 20))

arama_kutusu = ctk.CTkEntry(sidebar, placeholder_text="Arama...", height=35)
arama_kutusu.pack(padx=15, pady=5, fill="x")
arama_kutusu.bind("<KeyRelease>", lambda e: sohbetleri_listele(arama_kutusu.get()))

ctk.CTkButton(sidebar, text="+ Yeni Sohbet", fg_color="#2ecc71", hover_color="#27ae60", command=yeni_sohbet).pack(pady=10, padx=15, fill="x")

sidebar_scroll = ctk.CTkScrollableFrame(sidebar, fg_color="transparent")
sidebar_scroll.pack(fill="both", expand=True, padx=5, pady=5)

# Ana Alan
main_area = ctk.CTkFrame(app, corner_radius=0)
main_area.pack(side="right", fill="both", expand=True)

ust_panel = ctk.CTkFrame(main_area, height=60, fg_color="transparent")
ust_panel.pack(fill="x", padx=20, pady=10)

durum_label = ctk.CTkLabel(ust_panel, text="Z-Bot Çevrimiçi 🌐", font=("Arial", 13, "bold"), text_color="#2ecc71")
durum_label.pack(side="left")

ses_anahtari = ctk.CTkSwitch(ust_panel, text="Ses", progress_color="#2ecc71")
ses_anahtari.select(); ses_anahtari.pack(side="right")

sohbet_alani = ctk.CTkTextbox(main_area, font=("Segoe UI", 16), state="disabled", border_width=1, border_color="#3d3d3d")
sohbet_alani.pack(padx=20, pady=5, fill="both", expand=True)

input_frame = ctk.CTkFrame(main_area, fg_color="transparent")
input_frame.pack(fill="x", padx=20, pady=20)

giris_kutusu = ctk.CTkEntry(input_frame, placeholder_text="Mesaj gönder veya /google yaz...", height=55)
giris_kutusu.pack(side="left", fill="x", expand=True, padx=(0, 10))
app.bind('<Return>', lambda e: gonder())

ctk.CTkButton(input_frame, text="GÖNDER", width=130, height=55, font=("Arial", 15, "bold"), command=gonder).pack(side="right")

sohbetleri_listele()
app.mainloop()
