import boto3
import xml.etree.ElementTree as ET
from typing import List, Dict
from datetime import datetime
import logging
from botocore.exceptions import ClientError
from dotenv import load_dotenv
load_dotenv()

# 로깅 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class CorporationDataLoader:
    def __init__(self, table_name: str = 'corporation'):
        self.dynamodb = boto3.resource('dynamodb')
        self.table = self.dynamodb.Table(table_name)

    def parse_xml(self, file_path: str) -> List[Dict]:
        """XML 파일을 파싱하여 기업 정보 리스트를 반환"""
        try:
            tree = ET.parse(file_path)
            root = tree.getroot()

            corporations = []
            for corp in root.findall('list'):
                # stock_code가 빈 문자열이면 "N/A"로 대체
                stock_code = corp.find('stock_code').text.strip()
                if not stock_code:  # 빈 문자열이면
                    stock_code = "N/A"

                corporation = {
                    'corp_code': corp.find('corp_code').text,
                    'corp_name': corp.find('corp_name').text,
                    'corp_name_eng': corp.find('corp_eng_name').text,
                    'stock_code': stock_code,
                    'modify_date': corp.find('modify_date').text,
                    'updated_at': datetime.now().isoformat()
                }
                corporations.append(corporation)

            logger.info(f"Successfully parsed {len(corporations)} corporations from XML")
            return corporations

        except ET.ParseError as e:
            logger.error(f"Failed to parse XML file: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error while parsing XML: {e}")
            raise

    def batch_write_items(self, items: List[Dict]) -> tuple[int, int]:
        """DynamoDB에 항목들을 배치로 작성"""
        success_count = 0
        failure_count = 0

        # DynamoDB는 한 번에 25개까지만 배치 작성 가능
        batch_size = 25
        for i in range(0, len(items), batch_size):
            batch = items[i:i + batch_size]
            try:
                with self.table.batch_writer() as writer:
                    for item in batch:
                        try:
                            writer.put_item(Item=item)
                            success_count += 1
                        except ClientError as e:
                            logger.error(f"Failed to write item {item['corp_code']}: {e}")
                            failure_count += 1

                logger.info(f"Processed batch {i//batch_size + 1}: {len(batch)} items")

            except Exception as e:
                logger.error(f"Failed to process batch: {e}")
                failure_count += len(batch)

        return success_count, failure_count

    def load_data(self, file_path: str) -> tuple[int, int]:
        """XML 파일의 데이터를 DynamoDB에 로드"""
        try:
            # XML 파싱
            corporations = self.parse_xml(file_path)

            # 데이터 적재
            success_count, failure_count = self.batch_write_items(corporations)

            logger.info(f"""
            Data loading completed:
            - Total items: {len(corporations)}
            - Successfully loaded: {success_count}
            - Failed to load: {failure_count}
            """)

            return success_count, failure_count

        except Exception as e:
            logger.error(f"Failed to load data: {e}")
            raise

def main():
    try:
        # 로더 인스턴스 생성
        loader = CorporationDataLoader()

        # 데이터 로드 실행
        file_path = "CORPCODE.xml"
        success_count, failure_count = loader.load_data(file_path)

        # 결과 출력
        print(f"""
        Data Loading Results:
        - Successfully loaded: {success_count} items
        - Failed to load: {failure_count} items
        """)

    except Exception as e:
        logger.error(f"Main execution failed: {e}")
        raise

if __name__ == "__main__":
    main()
