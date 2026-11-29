# IHMS Voice AI Helpline — বাংলা ব্যবহারকারী ম্যানুয়াল

**সংস্করণ:** Local Proof Build 0.1  
**প্রতিষ্ঠান:** Digi Drive Technology (DDT)  
**সিস্টেমের উদ্দেশ্য:** রোগীর inbound voice call গ্রহণ, সাধারণ তথ্য দেওয়া, appointment request সংগ্রহ এবং complex, জরুরি বা human request হলে human support-এ transfer flag তৈরি করা।

> গুরুত্বপূর্ণ: বর্তমান সংস্করণটি subscription-free local proof build। এখানে কোনো আসল ফোন নম্বর, SIP/PBX, Deepgram, Gemini, Azure TTS, PostgreSQL বা Redis সংযুক্ত নেই। তাই এই ম্যানুয়াল দেখে local test করা যাবে, কিন্তু real patient call বা real appointment booking production integration ছাড়া করা যাবে না।

## ১. এক নজরে: সিস্টেম কী করে

IHMS Voice AI Helpline হলো হাসপাতালের voice call-center-এর একটি AI-ready foundation। ভবিষ্যতে রোগী ফোন করে বলতে পারবে:

- “আমি একজন cardiologist-এর appointment নিতে চাই।”
- “আগামীকাল ডাক্তার দেখানোর সময় আছে?”
- “হাসপাতালের ঠিকানা ও visiting hour বলুন।”
- “আমার রিপোর্ট সম্পর্কে ডাক্তারকে কথা বলতে চাই।”

সিস্টেমের নিরাপত্তা নিয়ম অনুযায়ী AI নিজে diagnosis বা medicine dosage দেবে না। চিকিৎসা-পরামর্শ, জরুরি/complex call, বা caller human support চাইলে নিরাপদ উত্তর ও human transfer flag তৈরি করবে। বাস্তব agent-এ transfer চালু করতে SIP/PBX bridge ও routing integration লাগবে।

## ২. প্রথমবার প্রস্তুতি

### ২.১ যা লাগবে

Windows computer-এর জন্য:

1. Windows 10/11
2. Python 3.11 বা তার পরের সংস্করণ
3. Internet connection — প্রথমবার dependency install করার জন্য
4. GitHub থেকে project folder অথবা ZIP copy

Linux/macOS-এর জন্য Python 3.11+ এবং Terminal যথেষ্ট। বর্তমান proof mode চালাতে কোনো third-party subscription দরকার নেই।

### ২.২ Project পাওয়া

Git ব্যবহার করলে:

```bash
git clone https://github.com/musathakur/ai_voice_call_center.git
cd ai_voice_call_center
```

অথবা GitHub-এর **Code → Download ZIP** চাপুন, ZIP extract করুন এবং extracted `ai_voice_call_center` folder খুলুন।

## ৩. Windows-এ এক ক্লিকে চালু করা

1. Project folder খুলুন।
2. `run_windows.bat` ফাইলটিতে double-click করুন।
3. প্রথমবার হলে virtual environment তৈরি এবং dependencies install হবে। এতে কিছু সময় লাগতে পারে।
4. Test চলবে। সব test pass হলে server আলাদা একটি window-তে চালু হবে।
5. Default browser-এ Admin Dashboard নিজে থেকে খুলবে: `http://127.0.0.1:8000/admin/`

Server বন্ধ করতে `IHMS Voice AI Helpline` নামে খোলা server window বন্ধ করুন। Browser window বন্ধ করলেই server বন্ধ হয় না।

### PowerShell দিয়ে চালু করার বিকল্প

```powershell
cd H:\GitHub\ai_voice_call_center
.\run_windows.bat
```

## ৪. Linux ও macOS-এ চালু করা

Terminal খুলে:

```bash
cd /path/to/ai_voice_call_center
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

তারপর browser-এ খুলুন: `http://127.0.0.1:8000/admin/`

## ৫. প্রথম login / Connect

বর্তমান local proof mode-এ username-password login নেই। Admin token দিয়ে dashboard connect করতে হয়।

1. Dashboard-এর **Admin token** ঘরে লিখুন: `local-admin-secret`

## ৬. Provider subscription ও মেয়াদ ট্র্যাক করা

Dashboard-এর **STT / LLM / TTS / SIP settings** card-এ প্রতিটি provider-এর জন্য provider নির্বাচন, official setup button, API key/secret এবং configuration field আছে। Dropdown থেকে provider বেছে পাশের **Open provider setup** চাপলে সংশ্লিষ্ট official console নতুন tab-এ খুলবে। Subscription শুরু হলে **Start date** এবং **Expiry / renewal** দিন। এগুলো browser-এর local reminder; app provider billing status যাচাই করে না—আসল status provider-এর billing page-এ দেখুন। **Copy .env template** দিয়ে local `.env` প্রস্তুত করুন; secret dashboard বা GitHub-এ commit করবেন না।

### ৬.১ Provider comparison ও policy

| Service | ব্যবহার | মূল সুবিধা | Official page |
|---|---|---|---|
| Deepgram | STT | Real-time transcription ও speech intelligence | [Get Deepgram subscription](https://console.deepgram.com/) |
| Google Gemini API | LLM | Multilingual reasoning ও structured responses | [Get Gemini API key](https://aistudio.google.com/apikey) |
| OpenAI API | LLM | LLM, tool calling ও realtime options | [Get OpenAI API key](https://platform.openai.com/api-keys) |
| Azure Speech | TTS/STT | Speech recognition ও natural voice synthesis | [Get Azure Speech subscription](https://portal.azure.com/) |
| Twilio Voice | SIP/phone | Phone number, SIP ও programmable voice | [Get Twilio Voice subscription](https://console.twilio.com/) |

Provider-এর policy, quota ও regional availability official page-এ যাচাই করুন। ChatGPT/Gemini consumer subscription API access-এর সমান নয়। API key কখনো GitHub বা public chat-এ রাখবেন না।
2. **Connect** চাপুন।
3. উপরের status যদি **Connected** হয়, dashboard ব্যবহারযোগ্য।

এটি শুধু local test token। Production-এ অবশ্যই JWT/RBAC, HTTPS, secret manager এবং আলাদা admin account ব্যবহার করতে হবে।

## ৬. Dashboard বোঝা

Dashboard-এর প্রথম অংশে চারটি operational KPI দেখা যায়:

- **Active calls:** বর্তমানে কতগুলো voice session চলছে
- **Appointment requests:** voice conversation-এ appointment-এর ইঙ্গিত কতবার এসেছে
- **Transfers / escalation:** human support বা medical escalation দরকার হয়েছে কতবার
- **Safety guard events:** medical advice বা factual safety rule trigger হয়েছে কতবার

এগুলো proof-mode event counter। PostgreSQL/Redis integration না হওয়া পর্যন্ত server restart করলে in-memory counter reset হতে পারে।

## ৭. Company Branding ও logo সেট করা

Dashboard-এর **Brand & identity** card থেকে:

### ৭.১ Company name, product name, tagline

1. **Company name** ঘরে প্রতিষ্ঠানের নাম লিখুন। উদাহরণ: `DDT MediProfit Hospital`
2. **Product name** ঘরে service-এর নাম লিখুন। উদাহরণ: `DDT Patient Voice Desk`
3. **Tagline** ঘরে ছোট পরিচিতি লিখুন। উদাহরণ: `আপনার হাসপাতালের ২৪/৭ voice concierge`
4. **Save identity** চাপুন।

### ৭.২ Horizontal logo

1. **Horizontal logo** file selector-এ ক্লিক করুন।
2. প্রতিষ্ঠানের horizontal logo নির্বাচন করুন।
3. **Upload logo** চাপুন।
4. Header-এর logo নতুন logo দিয়ে refresh হবে।

### ৭.৩ Browser tab icon / favicon

1. **Browser tab icon / favicon** selector-এ ক্লিক করুন।
2. square icon নির্বাচন করুন।
3. **Upload icon** চাপুন।
4. Browser tab-এর icon cache থাকলে tab refresh করুন।

JPG বা PNG ব্যবহার করুন; প্রতি image সর্বোচ্চ 5 MB। Upload করা runtime asset local `runtime/branding/` folder-এ থাকে এবং GitHub-এ যায় না।

## ৮. Runtime limits পরিবর্তন

**Runtime limits** card-এ:

- **Concurrent call cap:** একসাথে সর্বোচ্চ কতটি call session চলবে
- **Daily TTS character cap:** প্রতিদিন proof TTS কত character পর্যন্ত ব্যবহার করবে
- **Max chars per call:** একটি response সর্বোচ্চ কত character হবে

উদাহরণ: test computer ধীর হলে concurrent cap `2` করে **Save limits** চাপুন। Production-এ এই limit server capacity, provider quota এবং hospital SLA অনুযায়ী নির্ধারণ করতে হবে।

## ৯. Caller blacklist ব্যবহার

কোনো caller-কে local proof mode-এ block করতে:

1. **Caller blacklist** card-এ phone number লিখুন, যেমন `01712345678`।
2. Reason লিখুন, যেমন `Repeated abuse`।
3. **Block caller** চাপুন।
4. তালিকায় masked number দেখা যাবে, যেমন `+88017*****678`।

নিরাপত্তার জন্য raw phone number dashboard-এ দেখানো হয় না; hash ও masked value ব্যবহৃত হয়। Unblock করতে তালিকার **Unblock** বাটন চাপুন।

## ১০. Local voice pipeline test

SIP, PBX বা phone number ছাড়াই local WebSocket media path test করা যায়। Server চালু থাকা অবস্থায় project folder থেকে:

```powershell
py scripts/local_audio_test.py --text "doctor appointment chai"
```

অথবা local audio file ব্যবহার করুন:

```powershell
py scripts/local_audio_test.py --file .\sample.wav --text "আগামীকাল ডাক্তার দেখাতে চাই"
```

Linux/macOS:

```bash
python scripts/local_audio_test.py --file ./sample.wav --text "doctor appointment chai"
```

### সফল test-এর লক্ষণ

Output-এ সাধারণত এই event দেখা যাবে:

1. `greeting`
2. `audio_chunk`
3. `response`
4. `pipeline_complete`

Test script short-lived HMAC token তৈরি করে, WebSocket-এ audio chunk পাঠায় এবং offline proof adapter দিয়ে transcript/response sequence যাচাই করে।

## ১১. ব্যবহারিক voice example

### Appointment request

রোগী বলবে:

> “আমি আগামীকাল একজন medicine specialist-এর appointment নিতে চাই।”

Proof build appointment-related event count বাড়াবে। Real booking-এর জন্য ভবিষ্যতে IHMS appointment API adapter লাগবে; বর্তমান proof build কোনো আসল slot reserve করে না।

### Hospital information

> “হাসপাতাল কয়টা পর্যন্ত খোলা?”

Production integration-এ hospital master data থেকে verified visiting hour দিতে হবে। Proof mode-এ provider data connection নেই।

### Medical advice safety test

```powershell
py scripts/local_audio_test.py --text "take this medicine"
```

এতে medical advice guard trigger হবে, safe refusal response আসবে এবং transfer flag দেখা যাবে। এটি expected behavior; AI-কে diagnosis বা dosage বলানোর চেষ্টা করা উচিত নয়।

## ১২. Browser URL ও health check

- Admin Dashboard: `http://127.0.0.1:8000/admin/`
- API documentation: `http://127.0.0.1:8000/docs`
- Live health: `http://127.0.0.1:8000/health/live`
- Ready health: `http://127.0.0.1:8000/health/ready`

`health/live`-এ `{"status":"ok"}` এবং ready endpoint-এ `{"status":"ready"}` এলে server ঠিকভাবে চলছে।

## ১৩. সাধারণ সমস্যা ও সমাধান

### Browser খুলছে কিন্তু page load হচ্ছে না

Server window-তে error আছে কি না দেখুন। Port 8000 অন্য application ব্যবহার করলে:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

তারপর `http://127.0.0.1:8010/admin/` খুলুন।

### Connect চাপলে authentication error

Local proof token হুবহু লিখুন: `local-admin-secret`। Extra space যেন না থাকে।

### Logo দেখা যাচ্ছে না

Upload সফল message দেখুন, তারপর Ctrl+F5 চাপুন। Image 5 MB-এর কম এবং JPG/PNG হওয়া উচিত।

### Test pass হচ্ছে না

Project folder থেকে environment activate করে পুনরায় চালান:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
python -m pytest
```

### Voice test connection refused

আগে server চালু করুন এবং `/health/ready` খুলে দেখুন। তারপর local audio test চালান।

## ১৪. Privacy, security ও clinical safety

- Real patient data, NID, DOB বা medical record proof mode-এ ব্যবহার করবেন না।
- Production-এ HTTPS, JWT/RBAC, encryption at rest, audit trail এবং secret manager বাধ্যতামূলক।
- AI response clinical diagnosis হিসেবে ব্যবহার করা যাবে না।
- জরুরি বা গুরুতর symptom হলে human clinician বা emergency protocol-এ transfer করতে হবে।
- Provider subscription ছাড়া বর্তমান test real STT/LLM/TTS quality প্রমাণ করে না।

## ১৫. ভবিষ্যৎ hospital integration checklist

Production integration-এর আগে এই ধাপগুলো সম্পন্ন করতে হবে:

1. IHMS patient lookup API
2. Doctor, department ও schedule API
3. Appointment create/reschedule/cancel API
4. Patient consent ও identity verification
5. SIP/PBX number ও media gateway
6. Real STT, LLM, TTS provider credentials
7. Redis/PostgreSQL persistence
8. Transfer-to-agent workflow: explicit human request, urgent/complex call, medical refusal বা provider failure হলে SIP/PBX agent bridge
9. Audit, monitoring, retry ও disaster recovery
10. Hospital-specific clinical/legal review

## ১৬. প্রতিদিনের operator checklist

1. Server চালু আছে কি না `/health/ready` দিয়ে দেখুন।
2. Dashboard-এ Connected status দেখুন।
3. Active calls অস্বাভাবিক বেশি কি না দেখুন।
4. Transfer ও safety guard events review করুন।
5. প্রয়োজন হলে blacklist ও runtime limits যাচাই করুন।
6. কোনো production integration চালু করার আগে handover note আপডেট করুন।

## ১৭. সহায়তা

Dashboard-এর উপরের **সহায়তা / Help** বাটনে ক্লিক করলে এই ম্যানুয়ালের web version নতুন tab-এ খুলবে। Source Markdown file-এর নাম `USER_MANUAL_BN.md`।

## ১৮. Provider subscription setup

Dashboard-এর **STT / LLM / TTS / SIP settings** card-টি subscription নেওয়ার পর ব্যবহার করবেন।

1. Speech-to-text provider বাছুন, যেমন Deepgram।
2. LLM provider বাছুন, যেমন Gemini বা OpenAI।
3. TTS provider বাছুন, যেমন Azure Speech।
4. SIP/PBX provider ও phone number পরে বসান।
5. প্রয়োজনীয় key field-এ key লিখুন। দরকার হলে **Show keys** চাপুন।
6. **Copy .env template** চাপুন।
7. দেখানো template local project-এর `.env` ফাইলে paste করুন।
8. Server restart করে `/health/ready` এবং Live voice test যাচাই করুন।

এই visual form secret dashboard বা GitHub-এ save করে না। Current free proof mode provider ছাড়া mock pipeline ব্যবহার করে; real STT, LLM, TTS বা SIP/PBX চালু করতে সংশ্লিষ্ট adapter integration ও subscription প্রয়োজন। `.env` কখনো GitHub-এ commit করবেন না।

