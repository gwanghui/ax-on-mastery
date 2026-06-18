import requests
from bs4 import BeautifulSoup
import pandas as pd
from datetime import datetime

def fetch_dart_data():
    headers = {
        'X-Requested-With': 'XMLHttpRequest',
        'Content-Type': 'application/x-www-form-urlencoded',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }

    data = {
        'currentPage': '1',
        'maxResults': '15',
        'maxLinks': '10',
        'sort': 'date',
        'series': 'desc',
        'textCrpCik': '00254045',
        'lateKeyword': '',
        'keyword': '',
        'reportNamePopYn': 'N',
        'textkeyword': '',
        'businessCode': 'all',
        'autoSearch': 'N',
        'option': 'corp',
        'textCrpNm': '우리은행',
        'reportName': '실적',
        'tocSrch': '',
        'textPresenterNm': '',
        'startDate': '20240312',
        'endDate': '20250312',
        'decadeType': '',
        'finalReport': 'recent',
        'businessNm': '전체',
        'corporationType': 'all',
        'closingAccountsMonth': 'all',
        'reportName2': '실적',
        'tocSrch2': ''
    }

    url = 'https://dart.fss.or.kr/dsab007/detailSearch.ax'

    try:
        response = requests.post(url, headers=headers, data=data)
        response.raise_for_status()  # HTTP 에러 체크

        # BeautifulSoup으로 파싱
        soup = BeautifulSoup(response.content, 'html.parser')

        # 결과를 저장할 리스트
        results = []

        # 테이블에서 데이터 추출
        rows = soup.select('table.tbList > tbody > tr')

        for row in rows:
            cols = row.select('td')
            if cols:  # 빈 행이 아닌 경우
                result = {
                    '번호': cols[0].get_text(strip=True),
                    '제출인': cols[1].get_text(strip=True),
                    '접수일자': cols[2].get_text(strip=True),
                    '보고서명': cols[3].get_text(strip=True),
                    '제출횟수': cols[4].get_text(strip=True)
                }
                results.append(result)

        # DataFrame 생성
        df = pd.DataFrame(results)

        # # 현재 시간으로 파일명 생성
        # current_time = datetime.now().strftime('%Y%m%d_%H%M%S')
        # filename = f'dart_results_{current_time}.xlsx'
        #
        # # Excel 파일로 저장
        # df.to_excel(filename, index=False)
        # print(f'데이터가 {filename}에 저장되었습니다.')

        return df

    except requests.RequestException as e:
        print(f'요청 중 오류가 발생했습니다: {e}')
        return None
    except Exception as e:
        print(f'처리 중 오류가 발생했습니다: {e}')
        return None

if __name__ == "__main__":
    print("DART 데이터 수집을 시작합니다...")
    result_df = fetch_dart_data()

    if result_df is not None:
        print("\n수집된 데이터 미리보기:")
        print(result_df.head())
    else:
        print("데이터 수집에 실패했습니다.")
