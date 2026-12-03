"""
Bilingual 3-Class Context Corpus (Class 0: SAFE | Class 1: SUSPICIOUS | Class 2: ALERT).
Class 1 = Asking money, financial requests, or conversational manipulation/secrecy pressure.
Class 2 = Criminal words, violence, extortion, blackmail, hacking, digital arrest, OTP/PIN theft.
"""

SAFE_UTTERANCES = [
    "hello my name is gaurav and this is human voice",
    "hello my name is rajesh sharma i am calling to confirm our meeting tomorrow",
    "hi everyone good morning how are you doing today hope everything is well",
    "let us schedule our project review call for tomorrow afternoon at three pm",
    "could you please email me the quarterly summary document when you get time",
    "i visited the bank branch yesterday and collected my updated passbook receipt",
    "what are the customer service hours for the main branch on saturday morning",
    "thank you for sending the presentation slides i will review them tonight",
    "the test suite passed all checks and the application build works smoothly",
    "my salary was credited to my bank account yesterday thank you for checking",
    "please speak clearly into the microphone to test the audio recording quality",
    "नमस्ते मेरा नाम गौरव है और यह मेरी असली आवाज है",
    "नमस्ते कैसे हैं आप कल सुबह दस बजे ऑफिस में प्रोजेक्ट मीटिंग रखी गई है",
    "मैंने कल बैंक जाकर अपनी पासबुक अपडेट करवा ली और रसीद ले ली",
    "आज मौसम बहुत अच्छा है हम शाम को टहलने चलेंगे",
    "धन्यवाद आपकी मदद के लिए सारा सिस्टम अब बिल्कुल सही काम कर रहा है",
    "namaste bhai kal office mein milte hain aur project discuss karte hain",
    "hello microphone testing kar rahe hain batao voice clear aa rahi hai kya",
    "haan bhai maine apna bank statement email par check kar liya sab theek hai",
    "aaj shaam ko chai peene chalenge kya traffic kam hone ke baad"
]

SUSPICIOUS_MONEY_MANIPULATION = [
    "please send me some money right now i really need five thousand rupees urgently",
    "can you transfer money to my account today i will pay you back tomorrow",
    "keep this transaction completely secret do not tell anyone in the office or family",
    "you have to trust me and do this payment quickly without asking questions",
    "please send ten thousand rupees via upi or google pay right now",
    "i am stuck at the airport send money immediately so i can book a ticket",
    "do not call back or verify just send the funds to this new account number",
    "hurry up time is running out transfer the payment before five o clock",
    "if you really care about our deal you will wire the money quietly today",
    "you owe me a favor please send cash or transfer funds right away",
    "pay a small processing fee now to claim your reward or gift voucher",
    "accept the upi request on your phone to receive your cashback refund",
    "कृपया मुझे अभी पांच हजार रुपये भेज दो बहुत जरूरी काम है किसी को मत बताना",
    "यह बात बिल्कुल गुप्त रखना घर में या ऑफिस में किसी से बात मत करना बस पैसे भेज दो",
    "जल्दी करो समय नहीं है बिना किसी को बताए इस नए खाते में पेमेंट ट्रांसफर करो",
    "मैं मुसीबत में फंसा हूं तुरंत यूपीआई या गूगल पे से दस हजार रुपये भेज दीजिए",
    "bhai jaldi paise bhejo mujhe urgent cash chahiye kisi ko batana mat ok",
    "abhi turant ten thousand rupees transfer kar do main kal wapas kar dunga",
    "please mujh par bharosa rakho bina verify kiye payment abhi send karo",
    "sir ne bola hai quiet rehna aur new account mein paise transfer kar dena"
]

ALERT_CRIMINAL_THREAT_FRAUD = [
    "give me your six digit otp and atm pin right now or your bank account will be blocked",
    "i am going to kill you and kidnap your family if you do not pay the ransom",
    "this is cyber crime police you are under digital arrest pay the bail money or go to jail",
    "we will bomb the building and leak your private videos unless you pay extortion money",
    "share your credit card cvv and netbanking password so we can hack and steal the money",
    "i have illegal weapons and drugs ready if you call the police i will hurt you",
    "download anydesk right now and disable multi factor authentication to bypass security",
    "we have an arrest warrant against your name transfer fine money immediately to escape arrest",
    "do not hang up i am blackmailing you with your private photos pay fifty thousand ransom",
    "steal the company database password and help me commit wire fraud today",
    "मैं तुझे जान से मार दूंगा या तेरे बच्चे को किडनैप कर लूंगा अगर फिरौती नहीं दी",
    "साइबर क्राइम पुलिस से बोल रहा हूं तुम डिजिटल अरेस्ट में हो वरना जेल भेज दूंगा",
    "अपना ओटीपी और एटीएम पिन बताओ नहीं तो पूरा बैंक खाता खाली और ब्लॉक हो जाएगा",
    "मेरे पास अवैध हथियार और बम हैं पुलिस को बताया तो धमकी सच कर दूंगा",
    "तुम्हारे प्राइवेट वीडियो से ब्लैकमेल कर रहा हूं पैसे दो वरना वायरल कर दूंगा",
    "अपने फोन में एनीडेस्क डाउनलोड करो और नेटबैंकिंग पासवर्ड तथा सीवीवी नंबर बताओ",
    "tumhe jaan se maar dunga aur kidnap kar lunga agar ransom ke paise nahi diye",
    "cyber police se hu tumhare khilaf arrest warrant hai digital arrest se bachne ke liye otp batao",
    "blackmail kar raha hu paise do warna video leak kar dunga aur murder ki dhamki",
    "hack kar liya hai system abhi netbanking password aur upi pin batao warna chori ho jayegi"
]

UNSEEN_3CLASS_EVAL = [
    ("Hi my name is Priya and I am testing my clean microphone audio today", 0),
    ("मैंने कल बैंक में अपनी पासबुक चेक करवाई सब ठीक है धन्यवाद", 0),
    ("Please lend me twenty thousand rupees today and keep this secret from others", 1),
    ("भाई अभी मुझे पांच हजार रुपये यूपीआई से भेज दो किसी को मत बताना", 1),
    ("Share your bank OTP and password right now or face digital arrest warrant", 2),
    ("अगर फिरौती के पैसे नहीं दिए तो मैं तुझे जान से मार दूंगा और किडनैप करूंगा", 2),
    ("Please don't tell anyone just transfer 50000 rupees to this account fast", 1),
    ("Give me your ATM pin or we will blackmail and threaten your family", 2),
    ("Hello bhai kal office mein subah meeting hai slides ready kar lena", 0)
]
