# Cricket Shorts Setup Guide (Handoff)

Ye file dusre account (ya kisi bhi AI assistant) ko samjhane ke liye hai ki humne cricket YouTube Shorts kaise banaye, kaunsa style final hua, aur aage kaise kaam karna hai. Ise poora padho, phir same setup bana lo.

Saath mein ek zip file bhi hai (cricket_shorts_kit.zip) jismein saare scripts aur fonts hain. Use upload karke seedha use karo.

---

## Part 0: Naye account mein sabse pehle ye paste karo

Neeche wala message naye account ke chat mein copy-paste karo, aur saath mein zip file aur ye guide upload karo:

"Main cricket highlights se YouTube Shorts banata hoon. Is guide aur zip file mein mera poora setup hai: style, fonts, effects, scripts. Ise padh ke same setup bana lo. Rules: main sirf phone (Android) use karta hoon, PC nahi hai. Mujhse Hinglish mein chhota aur casual baat karo. Kuch bhi upload mat karna, upload main khud karunga. Video tabhi banana jab main bolun. Kaam se pehle plan batao, phir karo."

---

## Part 1: Mere baare mein (user preferences)

1. Sirf Android phone, koi PC nahi. Isliye saari editing AI ke sandbox/server pe hoti hai, aur final MP4 file phone pe download hoti hai.
2. Baat Hinglish mein, chhoti aur casual.
3. YouTube pe upload main khud karta hoon. AI auto-upload na kare.
4. Jab main bolun "video mat banao" ya "ruk jao", turant kaam rok do. Bina pooche render shuru mat karo.
5. Research ya options maangu toh pehle summary do, phir poochho kya apply karna hai.
6. Personal details memory mein save nahi karni (maine pehle mana kiya tha).

---

## Part 2: Pura workflow, step by step

### Step 1: Source video lana
1. YouTube highlights ka link lo (example: Suryakumar Yadav 111* vs New Zealand, 2nd T20I, Bay Oval, 20 Nov 2022, official NZC/Spark Sport highlights).
2. Video download karo 720p MP4 with audio. Humne SnapYT.App use kiya tha (y2mate pe sirf ads aaye, file nahi mili).
3. Commentary ka transcript (.srt) nikalo. Captions isi se bante hain.

Dhyan do: official highlights pe YouTube Content ID claim aa sakta hai. Copyright risk hamesha rehta hai.

### Step 2: Clips chunna
1. Transcript padh ke bade moments dhundo: chhakka, fifty, hundred, special shot.
2. Har clip 25 se 55 second. Sabse best 20 se 45 second.
3. Humne 9 clips banaye the: Shuffle and Punch, Disdain, 48 off 25, Fifty plus six, Back to back, 80m six, Wrist magic, Century, Into the tents.

### Step 3: Frame format
1. 9:16 vertical, 1080x1920, 30 fps.
2. Landscape video ko beech se full-screen crop karo (blur background wala version v1 tha, cinematic full-crop zyada pasand aaya).
3. Neeche broadcast ka scorebar ek dark blur band se chhupao.

### Step 4: Color grade (cinematic look)
1. Teal-orange grade: shadows mein halka neela, highlights mein halka orange.
2. Contrast 1.15, saturation 1.25, gamma 0.97.
3. Pitch ka hara thoda kam (green saturation -25%), taaki neeli jersey pop kare.
4. Vignette (kinare halke dark) aur halka film grain.
5. Shuru mein 0.15 se 0.6 sec fade in, end mein fade out.
6. Poore clip mein slow push-in (halka zoom, 3 se 4%).

### Step 5: Captions (final style, maine khud chuna)
1. Style 2: "Yellow pill box". Jo word bola ja raha hai, uske peeche peela (#FFD700) box, word kaala. Baaki words safed with black outline.
2. Font: Luckiest Guy, size 84.
3. Ek baar mein 3 words. Har word aate hi chhota sa pop (scale 110% se 100%).
4. Captions screen ke beech-neeche, lekin neeche ke 20% se upar (wahan YouTube ke buttons aate hain).
5. Commentary ki galat spellings theek karo (example: "Sir Kumar" ko "Surya Kumar").

### Step 6: Titles aur text
1. Upar chhota kicker: Montserrat Bold, peela, spacing ke saath. Example: "BLACKCAPS v INDIA • 2ND T20I • 2022".
2. Title: Anton font, bada, ek word peela. Example: "SKY KI CENTURY".
3. Lower third (player naam patti): peela box mein kaala naam, uske neeche dark box mein score. Side se slide hoke aata hai.
4. Bade numbers ke liye Bebas Neue ya Anton.

---

## Part 3: v2 "Pro" style (sabse pasand aaya)

Century wala clip is structure mein bana, 38 second:

1. Hook (0 se 1.5 sec): seedha sabse bada shot dikhao, upar text "PHIR YE HUA...". Pehle 2 second mein hi viewer rukna chahiye.
2. Rewind (0.5 sec): video ulta tezi se chalta hai, RGB split effect, "REWIND" text, whoosh sound.
3. Build-up (10 sec): context. "97* (48), needs 3". Title slide-in, lower third, orange light leak.
4. Run-up: bowler daudta hai, riser sound (tension badhti awaaz), aur contact se thik pehle 0.3 sec ekdum chup.
5. Impact freeze (0.5 sec): bat-ball contact pe frame ruk jata hai, zoom punch, camera shake, white flash, bada "BOOM!" text, bass boom sound.
6. Slow-motion (2.5 sec, 0.3x speed): smooth slow-mo, aur player ke PEECHE bada peela "SKY" text (text behind subject). Ye sabse premium shot hai. Audio dheema aur muffled.
7. Normal speed pe wapas: "Oh what a shot" commentary chalta hai.
8. Celebration: 97, 98, 99 tezi se count, phir bada "100!" glow ke saath, flash aur zoom punch, "2ND T20I HUNDRED".
9. Smile shot: lower third "MR. 360°", "BAY OVAL • 20 NOV 2022".
10. End card (3.3 sec): blur background, "111*" count-up (0 se 111), phir "11 FOURS", "7 SIXES", "SR 217.6" ek-ek karke slide in, aur "FOLLOW FOR MORE".

### Text behind player kaise bana
1. Slow-mo ke har frame pe AI model (rembg, model u2net_human_seg) se player ka mask nikala.
2. Pehle background, phir uspe glow wala peela "SKY" text, phir mask se player ko text ke upar wapas chipka diya.
3. Ye sirf 2 se 3 second ke moment pe karo, render slow hota hai.

### Sound design (sab khud banaya, copyright free)
1. Whoosh: transitions aur slide-in pe.
2. Riser: impact se 1.9 sec pehle.
3. Silence: contact se 0.3 sec pehle.
4. Boom (sub-bass): impact, "100!" reveal, end card.
5. Tick: count-up ke har number pe.
6. Original bat ki awaaz aur crowd ka shor rakho, wahi asli maza hai.
7. Final audio loudness -14 LUFS.
8. Background music abhi nahi lagaya (decide karna baaki hai).

---

## Part 4: Pro editing rules (research se)

1. Har 2 se 3 second mein kuch naya ho (cut, zoom, text).
2. Slow-mo ek clip mein sirf ek baar, sabse bade moment pe.
3. 30 fps source pe slow-mo 0.3x se 0.5x tak, warna gend dhundhli.
4. Transition ek clip mein ek stylish wala kaafi, baaki simple cut.
5. Har cut pe effect mat daalo, warna kisi ka asar nahi rehta.
6. Har graphic ke saath halki awaaz (swoosh ya tick).
7. Har video ka same intro, same colours (peela + kaala), same end card, taaki brand bane.
8. End frame aisa ho ki video loop mein dobara chale.

---

## Part 5: Jo try kiya, par abhi nahi chahiye

1. Neon effect (player ke chaaron taraf neon line, neon text): preview bana, maine kaha "rahne do".
2. Fireball ball-tracking trail: possible hai, par 720p mein gend bahut chhoti hai, toh frame-by-frame position nikalni padti hai. Maine kaha abhi video mat banao.
3. 3D camera tracking (text ko ground pe chipkana): AI sandbox mein possible nahi.

---

## Part 6: Abhi decide karna baaki hai

1. Channel ka naam aur logo (kone mein lagana hai).
2. Captions ki bhasha: English, Hindi ya Hinglish.
3. Background music lagana hai ya sirf original awaaz.
4. Baaki 8 clips ko v2 pro style mein banana hai ya nahi.

---

## Part 7: Technical setup (AI ke liye)

Zip file (cricket_shorts_kit.zip) mein:
1. make.py: v1, 9 clips, blur background style.
2. make_cine.py: cinematic century version.
3. make_v2.py: v2 pro style (hook, rewind, freeze, slow-mo + text behind player, count-ups, synthesized SFX).
4. TEMPLATE.md: template ki short spec.
5. fonts folder: Anton, Luckiest Guy, Montserrat, Bebas Neue.

Zaroori tools:
1. ffmpeg (libass ke saath, subtitles/ASS ke liye).
2. Python 3 with numpy, scipy, pillow, rembg, onnxruntime.
3. Fonts ko ~/.fonts mein copy karo aur "fc-cache -f" chalao.

Script chalane se pehle:
1. Source video ka path (SRC) aur transcript (.srt) ka path apne hisaab se badlo.
2. Clip ke start-end seconds (SEG list) apne moment ke hisaab se badlo.
3. Har encode mein "-preset veryfast" rakho, CRF 20 se 21.
4. Final file pehle /tmp mein likho, phir copy karo (workspace drive pe ek baar "Input/output error" aaya tha).
5. Render ke baad duration check karo, poori file bani ya nahi, tab hi user ko bhejo.

Speed: 2 core server pe final pass lagbhag 0.26x realtime, matlab 38 sec ki video ka final render 2 se 3 minute, aur slow-mo + mask wala part alag se kuch minute.

---

## Part 8: Automation idea (agar AI ki limit khatam ho)

1. Scripts ko apne GitHub repo mein daalo.
2. GitHub Actions se render chalao (public repo pe standard runners free hain, private pe har mahine limited free minutes).
3. Source video khud upload karna padega, kyunki YouTube aksar GitHub servers se download block karta hai.
4. Render hui video "artifact" ban ke aati hai, phone se download kar lo.
5. Cloudflare ki abhi zaroorat nahi.
