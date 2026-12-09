import os
import json
import re
from typing import Dict, Any
from google import genai
from google.genai import types

STYLE_GUIDELINES = {
    "horror": (
        "แนวเรื่องสยองขวัญ / เรื่องผีไทย / ตำนานลี้ลับ บรรยากาศมืดมน หลอน น่ากลัว "
        "บรรยากาศ dark atmospheric, foggy, eerie moonlight, haunted mood, dramatic shadows"
    ),
    "mystery": (
        "แนวสืบสวน / ความลึกลับทางประวัติศาสตร์ / คดีปริศนา บรรยากาศน่าค้นหา ลุ้นระทึก "
        "บรรยากาศ mysterious shadows, vintage mood, dramatic chiaroscuro lighting, suspenseful atmosphere"
    ),
    "drama": (
        "แนวดราม่าชีวิต / บทเรียนความรัก / หักมุมสะเทือนอารมณ์ สไตล์ ReelShort "
        "บรรยากาศ emotional storytelling, expressive characters, warm and cool contrast lighting, heartfelt mood"
    ),
    "motivation": (
        "แนวสร้างแรงบันดาลใจ / ปรัชญาชีวิต / จิตวิทยาความสำเร็จ สไตล์ Stoic หรือ Luxury "
        "บรรยากาศ epic scale, golden hour glow, noble and inspiring mood, dramatic lighting"
    ),
    "history": (
        "แนวประวัติศาสตร์โบราณ / วีรบุรุษ / อารยธรรมที่สาบสูญ "
        "บรรยากาศ historical epic, grand ancient architecture, atmospheric lighting, heroic composition"
    ),
}

ART_STYLE_GUIDELINES = {
    "realistic_painting": (
        "ภาพวาดสมจริง (Realistic Digital Painting & Fine Oil Painting): "
        "realistic digital painting, masterwork oil painting style, painterly brushwork, rich textured canvas, "
        "dramatic chiaroscuro lighting, highly detailed fine art illustration, cinematic concept art"
    ),
    "photorealistic": (
        "ภาพถ่ายสมจริง (Cinematic Photorealistic): "
        "photorealistic, ultra-realistic 8k photography, cinematic film lighting, shallow depth of field"
    ),
    "anime": (
        "ภาพอนิเมะ (Cinematic Anime): "
        "high-budget anime movie key visual, Makoto Shinkai style lighting, detailed cel-shaded illustration, vibrant colors"
    ),
    "dark_fantasy": (
        "ภาพวาดดาร์กแฟนตาซี (Dark Fantasy Concept Art): "
        "dark fantasy digital painting, gothic oil illustration, moody atmospheric lighting, epic concept art"
    ),
}

def generate_reel_script(
    topic: str,
    style: str = "horror",
    num_scenes: int = 5,
    api_key: str = None,
    art_style: str = "realistic_painting"
) -> Dict[str, Any]:
    """
    สร้างบท Reels 9:16 (Hook, เนื้อเรื่องแบ่งฉาก, Prompt ภาพ, คำบรรยายภาษาไทย)
    """
    if not api_key:
        api_key = os.getenv("GEMINI_API_KEY", "")

    if not api_key:
        raise ValueError("ไม่พบ GEMINI_API_KEY กรุณากำหนดในไฟล์ .env หรือส่งผ่านพารามิเตอร์")

    client = genai.Client(api_key=api_key)
    style_info = STYLE_GUIDELINES.get(style, STYLE_GUIDELINES["horror"])
    art_info = ART_STYLE_GUIDELINES.get(art_style, ART_STYLE_GUIDELINES["realistic_painting"])

    system_instruction = (
        "คุณคือสุดยอดนักเขียนบทคลิปสั้น Viral ระดับโลกสำหรับ TikTok, Instagram Reels และ YouTube Shorts\n"
        "กฎเหล็ก:\n"
        "1. Hook (ประโยคเปิด 3 วินาทีแรก) ต้องหยุดนิ้วคนดูทันที ดึงดูด กระตุ้นความอยากรู้ หรือน่าตกใจ\n"
        "2. คำบรรยาย (narration) ต้องเป็นภาษาไทยธรรมชาติ มีจังหวะวรรคตอนที่เหมาะกับการพากย์เสียง\n"
        f"3. visual_prompt ต้องเป็นภาษาอังกฤษที่ละเอียด คมชัด คุมโทนตามสไตล์ภาพที่กำหนด ({art_info}) "
        "และระบุ vertical 9:16 composition เสมอ (ห้ามขัดแย้งกับสไตล์ภาพที่กำหนด)\n"
        "4. ตอบกลับเป็น JSON ที่ถูกต้องตาม Schema เท่านั้น ห้ามมีข้อความอื่นปน"
    )

    prompt = f"""
สร้างสคริปต์คลิปสั้นแนวตั้ง (Vertical Reel) ความยาวรวมประมาณ 45-60 วินาที
หัวข้อ: "{topic}"
แนวเรื่อง: "{style}" ({style_info})
สไตล์ภาพ: "{art_style}" ({art_info})
จำนวนฉาก: {num_scenes} ฉาก

โครงสร้าง JSON ที่ต้องการ:
{{
  "title": "ชื่อคลิปภาษาไทยที่น่ากดดูสุดๆ (Clickbait แต่ตรงประเด็น)",
  "hook": "ประโยคเปิด 1-2 ประโยคสำหรับฉากแรก (สะกดคนดูทันที)",
  "category": "{style}",
  "art_style": "{art_style}",
  "scenes": [
    {{
      "scene_id": 1,
      "narration": "ข้อความภาษาไทยสำหรับพากย์เสียงในฉากนี้ (ความยาว 15-25 คำ)",
      "visual_prompt": "Ultra-detailed English visual description matching the requested art style, vertical 9:16 composition, dramatic lighting, expressive composition",
      "camera_motion": "slow zoom in"
    }}
  ],
  "cta": "คำกระตุ้นท้ายคลิปภาษาไทย (เช่น คอมเมนต์บอกเรา หรือกดติดตามเพื่อดูต่อ)",
  "hashtags": ["#เรื่องผี", "#เรื่องสยองขวัญ", "#reels"]
}}
"""

    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            temperature=0.8,
        ),
    )

    raw_text = response.text.strip()
    # Clean json markdown tags if any
    raw_text = re.sub(r"^```json\s*", "", raw_text)
    raw_text = re.sub(r"\s*```$", "", raw_text)

    data = json.loads(raw_text)
    return data
