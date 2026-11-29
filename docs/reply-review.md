# Reply review (B5.2)

Every reply the app speaks, in the four forms, with sample values. Made by
`backend/scripts/reply_review.py` from `backend/app/understand/replies.py` — run it again after a fix.

**For the Gujarati and the Hindi speaker:** read each row aloud. Mark a reply that sounds wrong, mixes
two languages by mistake, or that a shopkeeper would not say. "UPI" stays in Latin letters on purpose.
Write the fix in the last column, or tell Person B.

## The hero read-back

- **Gujarati (romanized):** Ramesh bhai, ₹450 cash jama, 2 peti tel udhaar, ₹3,700. Baaki ₹4,500 thase. Sahi chhe?
- **Gujarati script:** રમેશભાઈ, ₹450 રોકડા જમા, 2 પેટી તેલ ઉધાર, ₹3,700. બાકી ₹4,500 થશે. બરાબર છે?
- **Hindi:** रमेश भाई, ₹450 नकद जमा, 2 पेटी तेल उधार, ₹3,700. बाकी ₹4,500 होगा. सही है?
- **English:** Ramesh bhai, ₹450 in cash paid, 2 cartons oil on credit, ₹3,700. Balance will be ₹4,500. Is that right?

## Gujarati (romanized)

| Reply | Text | OK? / fix |
|---|---|---|
| `repeat` | Maaf karjo, awaaj barabar sambhlayo nathi. Farithi bolo. | |
| `ask.customer` | Kona khata ma lakhu? Customer nu naam bolo. | |
| `ask.amount` | Ramesh bhai ne ketla rupiya? | |
| `ask.items` | Ramesh bhai ne kai item ane ketli quantity aapi? | |
| `ask.qty` | Ketlu tel? | |
| `ask.pack_size` | 1 peti tel ketla kilo? | |
| `ask.uncertain_amount` | Tame ₹4,500 kidhu? Sachi rakam bolo. | |
| `ask.amount_or` | Tame ₹4,500 kidhu ke ₹850? | |
| `ask.uncertain_qty` | Tel ketlu? Farithi quantity bolo. | |
| `ask.uncertain_product` | Kai vastu? tel sahi chhe? | |
| `ask.reject` | Shu badalvu chhe? Farithi bolo. | |
| `ask.field` | Aa vigat farithi bolo. | |
| `choose` | Ramesh Patel ke Ramesh Shah? | |
| `new_customer` | Navo customer 'Ramesh bhai' banavu? | |
| `open_field_for_typing` | Aa vigat card par type karo. | |
| `confirm.balance` | Baaki ₹4,500 thase. Sahi chhe? | |
| `confirm.advance` | ₹4,500 advance jama thase. Sahi chhe? | |
| `confirm.plain` | Sahi chhe? | |
| `confirm.low_stock` | Stock ma 2 j peti chhe. Chhata save karu? | |
| `line.payment` | ₹4,500 cash jama | |
| `line.credit_sale` | 2 tel udhaar, ₹4,500 | |
| `line.cash_sale` | 2 tel vechya, ₹4,500 cash | |
| `line.restock` | 2 tel aavya | |
| `saved` | Save thai gayu. | |
| `saved.balance` | Save thai gayu. Ramesh bhai nu baaki ₹4,500. | |
| `saved.advance` | Save thai gayu. Ramesh bhai nu ₹4,500 advance jama. | |
| `answer.balance` | Ramesh bhai nu baaki ₹4,500 chhe. | |
| `answer.advance` | Ramesh bhai nu ₹4,500 advance jama chhe. | |
| `answer.zero` | Ramesh bhai nu kai baaki nathi. | |
| `answer.stock` | Tel 2 peti bachyu chhe. | |
| `answer.day` | Aaje ₹4,500 cash, ₹850 UPI, ₹4,500 udhaar aapyu, 2 entry. | |
| `answer.day_cash` | Aaje ₹4,500 cash aavya. | |
| `answer.day_upi` | Aaje ₹850 UPI ma aavya. | |
| `answer.day_credit` | Aaje ₹4,500 udhaar aapyu, ₹850 udhaar paachu aavyu. | |
| `answer.sold` | Aaje vechayu: 2 peti. | |
| `answer.sold_none` | Aaje haji kai vechayu nathi. | |
| `advice.refuse` | Aa nirnay tamaro chhe. | |
| `advice.last_payment` | Chhelli payment 3 divas pehla, ₹4,500. | |
| `advice.no_payment` | Haji koi payment nathi. | |
| `advice.no_customer` | Customer nu naam sathe farithi puchho. | |
| `cancelled` | Thik chhe, entry cancel kari. | |
| `undone` | Chhelli entry cancel thai gai. | |
| `error.duplicate` | Aa entry hamna j save thai chhe. | |
| `error.conflict` | Hisaab badlai gayo. Farithi try karo. | |
| `error.expired` | Aa entry juni thai gai. Farithi bolo. | |
| `error.nothing_to_confirm` | Save karva mate kai nathi. Entry bolo. | |
| `error.nothing_to_undo` | Cancel karva mate koi entry nathi. | |
| `error.undo_too_old` | Chhelli entry 5 minute thi juni chhe. Cancel nahi thay. | |
| `error.already_reversed` | Chhelli entry pehla j cancel thai chhe. | |

## Gujarati script

| Reply | Text | OK? / fix |
|---|---|---|
| `repeat` | માફ કરજો, અવાજ બરાબર સંભળાયો નથી. ફરીથી બોલો. | |
| `ask.customer` | કોના ખાતામાં લખું? ગ્રાહકનું નામ બોલો. | |
| `ask.amount` | રમેશભાઈને કેટલા રૂપિયા? | |
| `ask.items` | રમેશભાઈને કઈ વસ્તુ અને કેટલી આપી? | |
| `ask.qty` | કેટલું તેલ? | |
| `ask.pack_size` | 1 પેટી તેલ કેટલા કિલો? | |
| `ask.uncertain_amount` | તમે ₹4,500 કીધું? સાચી રકમ બોલો. | |
| `ask.amount_or` | તમે ₹4,500 કીધું કે ₹850? | |
| `ask.uncertain_qty` | તેલ કેટલું? ફરીથી જથ્થો બોલો. | |
| `ask.uncertain_product` | કઈ વસ્તુ? તેલ બરાબર છે? | |
| `ask.reject` | શું બદલવું છે? ફરીથી બોલો. | |
| `ask.field` | આ વિગત ફરીથી બોલો. | |
| `choose` | Ramesh Patel કે Ramesh Shah? | |
| `new_customer` | નવો ગ્રાહક 'રમેશભાઈ' બનાવું? | |
| `open_field_for_typing` | આ વિગત કાર્ડ પર ટાઇપ કરો. | |
| `confirm.balance` | બાકી ₹4,500 થશે. બરાબર છે? | |
| `confirm.advance` | ₹4,500 એડવાન્સ જમા થશે. બરાબર છે? | |
| `confirm.plain` | બરાબર છે? | |
| `confirm.low_stock` | સ્ટોકમાં 2 જ પેટી છે. છતાં સેવ કરું? | |
| `line.payment` | ₹4,500 રોકડા જમા | |
| `line.credit_sale` | 2 તેલ ઉધાર, ₹4,500 | |
| `line.cash_sale` | 2 તેલ વેચ્યા, ₹4,500 રોકડા | |
| `line.restock` | 2 તેલ આવ્યા | |
| `saved` | સેવ થઈ ગયું. | |
| `saved.balance` | સેવ થઈ ગયું. રમેશભાઈનું બાકી ₹4,500. | |
| `saved.advance` | સેવ થઈ ગયું. રમેશભાઈનું ₹4,500 એડવાન્સ જમા. | |
| `answer.balance` | રમેશભાઈનું બાકી ₹4,500 છે. | |
| `answer.advance` | રમેશભાઈનું ₹4,500 એડવાન્સ જમા છે. | |
| `answer.zero` | રમેશભાઈનું કંઈ બાકી નથી. | |
| `answer.stock` | તેલ 2 પેટી બચ્યું છે. | |
| `answer.day` | આજે ₹4,500 રોકડા, ₹850 UPI, ₹4,500 ઉધાર આપ્યું, 2 એન્ટ્રી. | |
| `answer.day_cash` | આજે ₹4,500 રોકડા આવ્યા. | |
| `answer.day_upi` | આજે ₹850 UPI માં આવ્યા. | |
| `answer.day_credit` | આજે ₹4,500 ઉધાર આપ્યું, ₹850 ઉધાર પાછું આવ્યું. | |
| `answer.sold` | આજે વેચાયું: 2 પેટી. | |
| `answer.sold_none` | આજે હજી કંઈ વેચાયું નથી. | |
| `advice.refuse` | આ નિર્ણય તમારો છે. | |
| `advice.last_payment` | છેલ્લી ચુકવણી 3 દિવસ પહેલાં, ₹4,500. | |
| `advice.no_payment` | હજી કોઈ ચુકવણી નથી. | |
| `advice.no_customer` | ગ્રાહકના નામ સાથે ફરીથી પૂછો. | |
| `cancelled` | ઠીક છે, એન્ટ્રી કેન્સલ કરી. | |
| `undone` | છેલ્લી એન્ટ્રી કેન્સલ થઈ ગઈ. | |
| `error.duplicate` | આ એન્ટ્રી હમણાં જ સેવ થઈ છે. | |
| `error.conflict` | હિસાબ બદલાઈ ગયો. ફરીથી પ્રયત્ન કરો. | |
| `error.expired` | આ એન્ટ્રી જૂની થઈ ગઈ. ફરીથી બોલો. | |
| `error.nothing_to_confirm` | સેવ કરવા માટે કંઈ નથી. એન્ટ્રી બોલો. | |
| `error.nothing_to_undo` | કેન્સલ કરવા માટે કોઈ એન્ટ્રી નથી. | |
| `error.undo_too_old` | છેલ્લી એન્ટ્રી 5 મિનિટથી જૂની છે. કેન્સલ નહીં થાય. | |
| `error.already_reversed` | છેલ્લી એન્ટ્રી પહેલાં જ કેન્સલ થઈ છે. | |

## Hindi

| Reply | Text | OK? / fix |
|---|---|---|
| `repeat` | माफ़ कीजिए, आवाज़ ठीक से सुनाई नहीं दी. फिर से बोलिए. | |
| `ask.customer` | किसके खाते में लिखूं? ग्राहक का नाम बोलिए. | |
| `ask.amount` | रमेश भाई को कितने रुपये? | |
| `ask.items` | रमेश भाई को कौन सा सामान और कितनी मात्रा दी? | |
| `ask.qty` | कितना तेल? | |
| `ask.pack_size` | 1 पेटी तेल में कितने किलो? | |
| `ask.uncertain_amount` | आपने ₹4,500 कहा? सही रकम बोलिए. | |
| `ask.amount_or` | आपने ₹4,500 कहा या ₹850? | |
| `ask.uncertain_qty` | तेल कितना? फिर से मात्रा बोलिए. | |
| `ask.uncertain_product` | कौन सा सामान? तेल सही है? | |
| `ask.reject` | क्या बदलना है? फिर से बोलिए. | |
| `ask.field` | यह जानकारी फिर से बोलिए. | |
| `choose` | Ramesh Patel या Ramesh Shah? | |
| `new_customer` | नया ग्राहक 'रमेश भाई' बनाऊं? | |
| `open_field_for_typing` | यह जानकारी कार्ड पर टाइप कीजिए. | |
| `confirm.balance` | बाकी ₹4,500 होगा. सही है? | |
| `confirm.advance` | ₹4,500 एडवांस जमा होगा. सही है? | |
| `confirm.plain` | सही है? | |
| `confirm.low_stock` | स्टॉक में 2 ही पेटी है. फिर भी सेव करूं? | |
| `line.payment` | ₹4,500 नकद जमा | |
| `line.credit_sale` | 2 तेल उधार, ₹4,500 | |
| `line.cash_sale` | 2 तेल बेचा, ₹4,500 नकद | |
| `line.restock` | 2 तेल आया | |
| `saved` | सेव हो गया. | |
| `saved.balance` | सेव हो गया. रमेश भाई का बाकी ₹4,500. | |
| `saved.advance` | सेव हो गया. रमेश भाई का ₹4,500 एडवांस जमा. | |
| `answer.balance` | रमेश भाई का बाकी ₹4,500 है. | |
| `answer.advance` | रमेश भाई का ₹4,500 एडवांस जमा है. | |
| `answer.zero` | रमेश भाई का कुछ बाकी नहीं है. | |
| `answer.stock` | तेल 2 पेटी बचा है. | |
| `answer.day` | आज ₹4,500 नकद, ₹850 UPI, ₹4,500 उधार दिया, 2 एंट्री. | |
| `answer.day_cash` | आज ₹4,500 नकद आए. | |
| `answer.day_upi` | आज ₹850 UPI में आए. | |
| `answer.day_credit` | आज ₹4,500 उधार दिया, ₹850 उधार वापस आया. | |
| `answer.sold` | आज बिका: 2 पेटी. | |
| `answer.sold_none` | आज अभी कुछ नहीं बिका. | |
| `advice.refuse` | यह फ़ैसला आपका है. | |
| `advice.last_payment` | पिछला भुगतान 3 दिन पहले, ₹4,500. | |
| `advice.no_payment` | अभी तक कोई भुगतान नहीं. | |
| `advice.no_customer` | ग्राहक के नाम के साथ फिर से पूछिए. | |
| `cancelled` | ठीक है, एंट्री कैंसल की. | |
| `undone` | पिछली एंट्री कैंसल हो गई. | |
| `error.duplicate` | यह एंट्री अभी सेव हो चुकी है. | |
| `error.conflict` | हिसाब बदल गया. फिर से कोशिश कीजिए. | |
| `error.expired` | यह एंट्री पुरानी हो गई. फिर से बोलिए. | |
| `error.nothing_to_confirm` | सेव करने के लिए कुछ नहीं है. एंट्री बोलिए. | |
| `error.nothing_to_undo` | कैंसल करने के लिए कोई एंट्री नहीं है. | |
| `error.undo_too_old` | पिछली एंट्री 5 मिनट से पुरानी है. कैंसल नहीं होगी. | |
| `error.already_reversed` | पिछली एंट्री पहले ही कैंसल हो चुकी है. | |

## English

| Reply | Text | OK? / fix |
|---|---|---|
| `repeat` | Sorry, I did not hear that clearly. Please say it again. | |
| `ask.customer` | Which customer is this for? | |
| `ask.amount` | Ramesh bhai: how much money? | |
| `ask.items` | Ramesh bhai: which item, and how much? | |
| `ask.qty` | How much oil? | |
| `ask.pack_size` | How many kg in 1 carton of oil? | |
| `ask.uncertain_amount` | Did you say ₹4,500? Please say the amount again. | |
| `ask.amount_or` | Did you say ₹4,500 or ₹850? | |
| `ask.uncertain_qty` | How much oil? Please say the quantity again. | |
| `ask.uncertain_product` | Which item? Is it oil? | |
| `ask.reject` | What should I change? Please say it again. | |
| `ask.field` | Please say this detail again. | |
| `choose` | Ramesh Patel or Ramesh Shah? | |
| `new_customer` | Add 'Ramesh bhai' as a new customer? | |
| `open_field_for_typing` | Please type this detail on the card. | |
| `confirm.balance` | Balance will be ₹4,500. Is that right? | |
| `confirm.advance` | ₹4,500 will be in advance. Is that right? | |
| `confirm.plain` | Is that right? | |
| `confirm.low_stock` | Only 2 carton in stock. Save anyway? | |
| `line.payment` | ₹4,500 in cash paid | |
| `line.credit_sale` | 2 oil on credit, ₹4,500 | |
| `line.cash_sale` | 2 oil sold, ₹4,500 in cash | |
| `line.restock` | 2 oil received | |
| `saved` | Saved. | |
| `saved.balance` | Saved. Ramesh bhai now owes ₹4,500. | |
| `saved.advance` | Saved. Ramesh bhai has ₹4,500 in advance. | |
| `answer.balance` | Ramesh bhai owes ₹4,500. | |
| `answer.advance` | Ramesh bhai has ₹4,500 in advance. | |
| `answer.zero` | Ramesh bhai owes nothing. | |
| `answer.stock` | 2 cartons of oil left. | |
| `answer.day` | Today ₹4,500 cash, ₹850 UPI, ₹4,500 given on credit, 2 entries. | |
| `answer.day_cash` | Today ₹4,500 came in cash. | |
| `answer.day_upi` | Today ₹850 came by UPI. | |
| `answer.day_credit` | Today ₹4,500 given on credit, ₹850 collected. | |
| `answer.sold` | Sold today: 2 cartons. | |
| `answer.sold_none` | Nothing sold today yet. | |
| `advice.refuse` | That decision is yours. | |
| `advice.last_payment` | Last payment 3 days ago, ₹4,500. | |
| `advice.no_payment` | No payment yet. | |
| `advice.no_customer` | Please ask again with the customer's name. | |
| `cancelled` | Okay, the entry is cancelled. | |
| `undone` | The last entry is cancelled. | |
| `error.duplicate` | This entry was just saved. | |
| `error.conflict` | The account changed. Please try again. | |
| `error.expired` | This entry expired. Please say it again. | |
| `error.nothing_to_confirm` | There is nothing to save. Please say the entry. | |
| `error.nothing_to_undo` | There is no entry to cancel. | |
| `error.undo_too_old` | The last entry is older than 5 minutes. It cannot be cancelled. | |
| `error.already_reversed` | The last entry is already cancelled. | |
