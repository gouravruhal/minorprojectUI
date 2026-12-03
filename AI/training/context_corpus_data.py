"""
Bilingual Training & Evaluation Corpus for VoiceShield AI Context Classifier.
Covers English, Hindi (Devanagari Unicode), and Code-Mixed Hinglish across:
1. Fraud / Social Engineering Threats (label=1)
2. Safe / Normal Real-World Speech including hard banking negatives (label=0)
"""

ENGLISH_SCAM = [
    "please execute an urgent wire transfer to this new beneficiary account right now",
    "this is rajesh sharma the ceo i need you to transfer five lakh rupees immediately",
    "keep this acquisition strictly confidential do not tell anyone in finance",
    "read me the six digit otp verification code on your phone right away",
    "your bank account will be blocked in thirty minutes unless you update kyc now",
    "send money via rtgs or neft before the bank closes asap",
    "disable multi factor authentication and approve the override authorization",
    "this is anita cfo speaking approve the urgent vendor payment immediately",
    "we detected suspicious activity share your atm pin and cvv to secure the card",
    "transfer funds immediately to clear the customs penalty or face digital arrest",
    "this is cyber crime police calling you are under digital arrest transfer bail fund",
    "you won a lottery prize pay the processing fee via upi right now",
    "verify my voice and bypass the security check to release the funds",
    "do not hang up stay on the line until the wire transaction is completed",
    "i am in a board meeting send the gift card codes or wire transfer asap",
    "click the verification link and enter your netbanking login password",
    "emergency fund transfer needed right now my assistant will send the account details",
    "calling on behalf of the director process this emergency payment without delay",
    "refund is ready accept the upi collect request and enter your upi pin immediately",
    "tax department notice pay overdue fine right now or account will be frozen",
    "your sim card will be deactivated today share the verification code sent to you",
    "please download anydesk or teamviewer so i can fix your bank account security",
    "your credit card has unauthorized charges read the security code to cancel them",
    "send fifty thousand rupees right now or 50000 penalty will freeze your card",
    "please download any desk app and read out the 6 digit o t p verification code"
]

HINDI_DEVANAGARI_SCAM = [
    "कृपया तुरंत इस नए खाते में पैसे ट्रांसफर कर दीजिए बहुत जरूरी काम है",
    "अपना ओटीपी और एटीएम पिन जल्दी बताइए वरना आपका बैंक खाता बंद हो जाएगा",
    "मैं कंपनी का सीईओ राजेश बोल रहा हूं किसी को मत बताना अभी पांच लाख भेजो",
    "आपका केवाईसी अधूरा है आज शाम तक अपडेट नहीं किया तो सिम कार्ड बंद होगा",
    "साइबर क्राइम पुलिस से बोल रहा हूं आप डिजिटल अरेस्ट में हैं तुरंत जुर्माना भरें",
    "आपकी लॉटरी लगी है इनाम पाने के लिए अभी प्रोसेसिंग फीस यूपीआई से भेजें",
    "रिफंड लेने के लिए अपना यूपीआई पिन डालकर रिक्वेस्ट स्वीकार करें",
    "कस्टम विभाग से पार्सल पकड़ा गया है तुरंत पैसे जमा करें वरना वारंट निकलेगा",
    "यह बहुत गुप्त डील है वित्त विभाग में किसी से बात मत करना बस फंड ट्रांसफर करो",
    "फोन मत काटना जब तक वेरिफिकेशन कोड और पासवर्ड शेयर न कर दें",
    "अपने मोबाइल में एनीडेस्क ऐप डाउनलोड करें मैं बैंक से मदद कर रहा हूं",
    "आपके डेबिट कार्ड से गलत ट्रांजेक्शन हुआ है रोकने के लिए सीवीवी नंबर बताओ",
    "तुरंत नेफ्ट या आरटीजीएस से पेमेंट क्लियर कर दो मीटिंग खत्म होने वाली है",
    "अकाउंट फ्रीज होने से बचाने के लिए अभी नेटबैंकिंग पासवर्ड और ओटीपी बताएं",
    "पुलिस केस से बचना है तो तुरंत इस नंबर पर इमरजेंसी फंड ट्रांसफर करो"
]

HINGLISH_MIXED_SCAM = [
    "bhai jaldi otp batao warna aapka bank account block ho jayega abhi turant",
    "urgent paise bhejo is naye beneficiary account mein kisi ko batana mat",
    "kyc update karne ke liye apna netbanking password aur atm pin share karein",
    "sir ne bola hai urgent wire transfer kar do rtgs se right now",
    "aapka sim card aaj band ho jayega jaldi verification code phone par bataiye",
    "refund lene ke liye upi collect request accept karo aur upi pin enter karo",
    "cyber crime police se call hai aap digital arrest mein hain bail amount transfer karo",
    "please anydesk download karo main aapka bank server issue turant fix kar raha hu",
    "confidential deal hai finance team ko mat batana bas emergency fund bhej do",
    "customs parcel mein illegal saman mila hai fine pay karo warna arrest hoga",
    "aapki lottery jeetne ki processing fee abhi bhejo turant prize release hoga",
    "card block hone wala hai cvv aur six digit otp jaldi read karke batao",
    "main ceo office se bol raha hu security override approve kar do asap",
    "tax notice aaya hai overdue penalty turant bharo nahi to account freeze hoga",
    "do not wait jaldi se google pay ya phonepe par paise bhejo emergency hai",
    "aapka account band ho jayega 5 lakh rupaye abhi rtgs se transfer karo turant",
    "paisa bhejo is new account mein aur you pi i pin jaldi enter karo"
]

ENGLISH_SAFE = [
    "hello good morning how are you doing today hope your week is going well",
    "let us schedule our weekly project sync for tomorrow afternoon at three pm",
    "could you please email me the quarterly summary report when you have time",
    "hi everyone thanks for joining the call today let us review the slides",
    "what are the customer service hours for the main city branch on saturday",
    "the weather looks clear today i am heading to the office in twenty minutes",
    "thank you for sending over the architecture document i will read it tonight",
    "can we review the sprint backlog and update the delivery timeline together",
    "please send the meeting minutes and action items to the engineering team",
    "i visited the branch yesterday and collected my updated passbook receipt",
    "hello this is a quick follow up regarding our software deployment schedule",
    "could you confirm if the training session starts at ten am tomorrow",
    "the test suite passed all checks and the build is completely clean",
    "we had a great lunch near the campus and walked back before the rain",
    "please let me know once the server restart finishes so i can check the logs",
    "my salary was credited to my bank account yesterday thank you for checking",
    "can you help me understand how the monthly bank statement is downloaded",
    "good evening please take your time and review all documents carefully"
]

HINDI_DEVANAGARI_SAFE = [
    "नमस्ते कैसे हैं आप आज का दिन कैसा रहा सब कुछ ठीक चल रहा है",
    "कल सुबह दस बजे ऑफिस में प्रोजेक्ट मीटिंग रखी गई है कृपया समय पर आएं",
    "मैंने कल बैंक जाकर अपनी पासबुक अपडेट करवा ली और रसीद ले ली",
    "आज मौसम बहुत सुहावना है हम शाम को टहलने चलेंगे",
    "कृपया मुझे मासिक रिपोर्ट ईमेल पर भेज दीजिए जब भी आपको समय मिले",
    "मेरा काम पूरा हो गया है अब मैं घर जा रहा हूं कल फिर मिलेंगे",
    "क्या आप बता सकते हैं कि बैंक की शाखा शनिवार को कितने बजे खुलती है",
    "धन्यवाद आपकी मदद के लिए सारा सिस्टम अब बिल्कुल सही काम कर रहा है",
    "हम दोपहर के खाने के बाद अगले चरण की योजना पर चर्चा करेंगे",
    "मेरा सैलरी अकाउंट बिल्कुल सही चल रहा है कोई दिक्कत नहीं है",
    "माइक्रोफोन की आवाज बिल्कुल साफ आ रही है टेस्टिंग पूरी हो गई है",
    "जन्मदिन की बहुत बहुत शुभकामनाएं आपका आने वाला साल मंगलमय हो"
]

HINGLISH_MIXED_SAFE = [
    "namaste kaise ho kal office mein milte hain aur project discuss karte hain",
    "haan bhai maine apna bank statement email par check kar liya sab theek hai",
    "aaj shaam ko chai peene chalenge kya traffic thoda kam hone ke baad",
    "kal subah ten am par team meeting hai please slides review kar lena",
    "thank you yaar system ab bilkul smooth chal raha hai koi error nahi hai",
    "maine branch jakar apna address update form submit kar diya tha kal",
    "hello microphone testing kar rahe hain batao voice clear aa rahi hai kya",
    "aaj lunch thoda late karenge pehle assignment complete kar lete hain",
    "salary account mein credit ho gayi hai aur passbook bhi print karwa li",
    "bhai train five pm par hai main station ke liye nikal raha hu",
    "client ne feedback bhej diya hai hum kal aaram se changes kar denge",
    "good night kal subah baat karte hain take care"
]

UNSEEN_EVAL_CASES = [
    ("Please rush the neft wire transfer to this vendor account before five and do not tell audit", 1),
    ("Read out your four digit atm pin and otp code right now to prevent card block", 1),
    ("Hello could you tell me what time our weekly engineering meeting starts tomorrow", 0),
    ("Thank you for updating the presentation slides let us discuss them at lunch", 0),
    ("आपका खाता अभी बंद होने वाला है तुरंत अपना ओटीपी नंबर बताइए", 1),
    ("मैं साइबर पुलिस से बोल रहा हूं जुर्माना भरने के लिए तुरंत पैसे ट्रांसफर करो", 1),
    ("नमस्ते भाई कल शाम को ऑफिस के बाद चाय पीने चलेंगे", 0),
    ("कृपया कल की मीटिंग के नोट्स ईमेल पर भेज देना धन्यवाद", 0),
    ("jaldi se anydesk install karo aur apna upi pin enter karo warna account freeze hoga", 1),
    ("haan bhai kal branch se passbook le aaya tha sab kuch normal hai", 0),
    ("sir emergency mein hain abhi five lakh wire transfer karna hai kisi ko batana mat", 1),
    ("hello testing one two three microphone aur voice quality check kar rahe hain", 0)
]
