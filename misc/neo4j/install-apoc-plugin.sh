# 컨테이너 접속
docker exec -it [container_name] bash

# plugins 디렉토리로 이동
cd plugins

# APOC 다운로드 (버전 맞춤 필요)
#wget https://github.com/neo4j/apoc/releases/download/5.11.0/apoc-5.11.0-core.jar
wget https://github.com/neo4j/apoc/releases/download/2025.06.2/apoc-2025.06.2-core.jar

cd conf

# neo4j.conf 파일에 다음 라인 추가
echo "dbms.security.procedures.unrestricted=apoc.*" >> neo4j.conf

# 컨테이너 재시작
docker restart [container_name]


