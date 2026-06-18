import pdfplumber
import matplotlib.pyplot as plt
from collections import defaultdict

# 특정 PUA 문자가 실제로 무엇인지 확인하는 방법
def decode_pua_character(unicode_code: str):
    """PUA 문자 코드를 실제 문자로 변환"""
    char_code = int(unicode_code.replace('U+', ''), 16)
    char = chr(char_code)
    print(f"유니코드 {unicode_code} = '{char}'")
    return char

def analyze_font_mapping(pdf_path: str, page_num: int = 5):
    """PDF 문서의 폰트 정보와 문자 매핑을 분석"""
    
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[page_num - 1]
        
        print(f"=== 페이지 {page_num} 폰트 분석 ===\n")
        
        # 1. 페이지에서 사용된 모든 문자 정보 추출
        chars = page.chars
        font_info = defaultdict(list)
        pua_chars = []
        
        for char in chars:
            font_name = char.get('fontname', 'Unknown')
            text = char.get('text', '')
            
            # PUA 문자 확인 (U+E000-U+F8FF, U+F0000-U+10FFFF)
            if text and (
                '\uE000' <= text <= '\uF8FF' or 
                '\U000F0000' <= text <= '\U0010FFFF'
            ):
                pua_chars.append({
                    'text': text,
                    'unicode': f"U+{ord(text):04X}",
                    'fontname': font_name,
                    'x0': char.get('x0', 0),
                    'y0': char.get('y0', 0),
                    'x1': char.get('x1', char.get('x0', 0)),
                    'y1': char.get('y1', char.get('y0', 0)),
                    'size': char.get('size', 0)
                })
            
            font_info[font_name].append(text)
        
        # 2. 폰트별 사용 현황 출력
        print("📝 사용된 폰트 목록:")
        for font_name, texts in font_info.items():
            unique_chars = len(set(texts))
            total_chars = len(texts)
            print(f"  • {font_name}: {unique_chars}개 고유 문자, {total_chars}개 총 사용")
        
        print(f"\n🔍 PUA 문자 발견: {len(pua_chars)}개")
        
        # 3. PUA 문자 상세 정보
        for i, pua_char in enumerate(pua_chars, 1):
            print(f"\n  PUA 문자 #{i}:")
            print(f"    문자: {repr(pua_char['text'])}")
            print(f"    유니코드: {pua_char['unicode']}")
            print(f"    실제 문자: '{decode_pua_character(pua_char['unicode'])}'")
            print(f"    폰트: {pua_char['fontname']}")
            print(f"    위치: 좌상단({pua_char['x0']:.1f}, {pua_char['y0']:.1f}) -> 우하단({pua_char['x1']:.1f}, {pua_char['y1']:.1f})")
            print(f"    크기: {pua_char['size']:.1f}")
        
        return pua_chars

def visualize_pua_characters(pdf_path: str, page_num: int = 5):
    """PUA 문자를 페이지에서 시각화"""

    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[page_num - 1]

        # PUA 문자 찾기 - extract_words() 메서드 사용 (첫 번째 코드와 동일)
        pua_words = []
        all_words = page.extract_words(x_tolerance=10, keep_blank_chars=True)

        for word in all_words:
            text = word.get('text', '')
            # PUA 문자 확인 (모든 PUA 범위)
            has_pua = False
            for ch in text:
                if ('\uE000' <= ch <= '\uF8FF' or
                    '\U000F0000' <= ch <= '\U0010FFFF'):
                    has_pua = True
                    break

            if has_pua:
                pua_words.append({
                    'text': text,
                    'fontname': word.get('fontname', 'Unknown'),
                    'x0': word['x0'],
                    'top': word['top'],
                    'x1': word['x1'],
                    'bottom': word['bottom'],
                    'width': word.get('width', 0),
                    'height': word.get('height', 0)
                })

        if not pua_words:
            print("이 페이지에서 PUA 문자를 찾을 수 없습니다.")
            return pua_words

        # 페이지 이미지 생성
        img = page.to_image(antialias=True)

        # PUA 문자 위치에 박스 그리기
        for i, word in enumerate(pua_words):
            x0 = word['x0']
            top = word['top']
            x1 = word['x1']
            bottom = word['bottom']

            # 빨간 박스로 표시
            img.draw_rect([x0, top, x1, bottom], stroke='red', stroke_width=3)

            # 좌표 정보 출력 (디버그용)
            print(f"PUA 문자 #{i+1}: {repr(word['text'])} at ({x0:.1f}, {top:.1f}) -> ({x1:.1f}, {bottom:.1f})")

        # matplotlib으로 결과 표시 및 문자 번호 표시
        plt.figure(figsize=(15, 12))
        plt.imshow(img.annotated)

        # 각 PUA 문자 위치에 번호 표시
        for i, word in enumerate(pua_words, 1):
            x0 = word['x0']
            top = word['top']
            plt.text(x0, top - 10, f"#{i}", color='red', fontsize=12,
                    bbox=dict(boxstyle="round,pad=0.3", facecolor='white', edgecolor='red'))

        plt.title(f"PUA characters on page {page_num}")
        plt.axis('off')
        plt.show()

        return pua_words

def create_character_map_sample(pdf_path: str, page_num: int = 5):
    """문서에서 발견된 특수 문자들의 샘플 맵 생성"""
    
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[page_num - 1]
        
        # 모든 특수 문자 수집
        special_chars = defaultdict(list)
        
        for char in page.chars:
            text = char.get('text', '')
            if text:
                unicode_val = ord(text)
                font_name = char.get('fontname', 'Unknown')
                
                # 특수 문자 범위들
                if (
                    # PUA 영역
                    (0xE000 <= unicode_val <= 0xF8FF) or
                    (0xF0000 <= unicode_val <= 0x10FFFF) or
                    # 기타 특수 문자
                    (0x2000 <= unicode_val <= 0x206F) or  # 일반 구두점
                    (0x2070 <= unicode_val <= 0x209F) or  # 위첨자/아래첨자
                    (0x20A0 <= unicode_val <= 0x20CF) or  # 통화 기호
                    (0x2100 <= unicode_val <= 0x214F) or  # 문자양 기호
                    (0x2190 <= unicode_val <= 0x21FF) or  # 화살표
                    (0x2200 <= unicode_val <= 0x22FF) or  # 수학 연산자
                    (0x2300 <= unicode_val <= 0x23FF) or  # 기타 기술 기호
                    (0x2400 <= unicode_val <= 0x243F) or  # 제어 그림
                    (0x2500 <= unicode_val <= 0x257F) or  # 박스 그리기
                    (0x25A0 <= unicode_val <= 0x25FF)     # 기하학적 모양
                ):
                    special_chars[font_name].append({
                        'char': text,
                        'unicode': f"U+{unicode_val:04X}",
                        'description': get_unicode_description(unicode_val)
                    })
        
        # 결과 출력
        print("🗂️ 특수 문자 맵:")
        for font_name, chars in special_chars.items():
            if chars:
                print(f"\n📖 폰트: {font_name}")
                unique_chars = {}
                for char_info in chars:
                    key = char_info['unicode']
                    if key not in unique_chars:
                        unique_chars[key] = char_info
                
                for unicode_code, char_info in sorted(unique_chars.items()):
                    print(f"  {char_info['unicode']}: '{char_info['char']}' - {char_info['description']}")

def get_unicode_description(unicode_val: int) -> str:
    """유니코드 값에 대한 설명 반환"""
    if 0xE000 <= unicode_val <= 0xF8FF:
        return "Private Use Area (사용자 정의 영역)"
    elif 0xF0000 <= unicode_val <= 0x10FFFF:
        return "Supplementary Private Use Area"
    elif 0x2000 <= unicode_val <= 0x206F:
        return "General Punctuation (일반 구두점)"
    elif 0x2190 <= unicode_val <= 0x21FF:
        return "Arrows (화살표)"
    elif 0x2200 <= unicode_val <= 0x22FF:
        return "Mathematical Operators (수학 연산자)"
    elif 0x2500 <= unicode_val <= 0x257F:
        return "Box Drawing (박스 그리기)"
    elif 0x25A0 <= unicode_val <= 0x25FF:
        return "Geometric Shapes (기하학적 모양)"
    else:
        return "Special Character (특수 문자)"

# 테스트 호출
if __name__ == "__main__":
    # 실행
    FILE_PATH = "./data/day2_pdf_sample1.pdf"

    print("1️⃣ 폰트 및 PUA 문자 분석")
    pua_chars = analyze_font_mapping(FILE_PATH, 5)

    print("\n" + "="*60)
    print("2️⃣ PUA 문자 시각화")
    visualize_pua_characters(FILE_PATH, 5)

    print("\n" + "="*60) 
    print("3️⃣ 특수 문자 맵 생성")
    create_character_map_sample(FILE_PATH, 5)