#!/usr/bin/env python3
"""
caesar-chatbot.py

langchain-caesar / pycaesar 기반 대화형 챗봇 CLI.

AX on Mastery 백엔드(AppSync GraphQL)를 통해 일반 채팅 및 RAG 워크스페이스
질의를 수행합니다. appsync-chatbot.sh + appsync-chatbot.js와 동일한 기능을
Python(pycaesar + langchain-caesar) 패키지로 구현합니다.

사용법:
    python scripts/caesar-chatbot.py [SESSION_ID] [OPTIONS]

예시:
    # 대화형 채팅
    python scripts/caesar-chatbot.py

    # 초기 메시지와 함께 시작
    python scripts/caesar-chatbot.py --text "안녕하세요"

    # RAG 워크스페이스 지정
    python scripts/caesar-chatbot.py --workspace-id ws-abc123

    # 시맨틱 검색만 수행 (채팅 없이)
    python scripts/caesar-chatbot.py --workspace-id ws-abc123 --retrieve-only --text "AWS 보안"

    # AWS 프로필 지정
    python scripts/caesar-chatbot.py --aws-profile genai-general

    # 엔드포인트 직접 지정 (CloudFormation 조회 생략)
    python scripts/caesar-chatbot.py \\
        --graphql-endpoint https://xxx.appsync-api.ap-northeast-2.amazonaws.com/graphql \\
        --user-pool-id ap-northeast-2_XxxXxx \\
        --client-id 1a2b3c4d5e

환경 변수:
    COGNITO_USERNAME    Cognito 사용자명 (설정 시 입력 프롬프트 스킵)
    COGNITO_PASSWORD    Cognito 비밀번호 (설정 시 입력 프롬프트 스킵)
    AWS_REGION          AWS 리전 (기본값: ap-northeast-2)
"""

import argparse
import getpass
import json
import os
import readline  # noqa: F401 — input()의 한글 편집 지원에 필요
import sys
import urllib.request
import uuid
import warnings

# requests 라이브러리의 urllib3/chardet 버전 불일치 경고 억제
warnings.filterwarnings("ignore", message="urllib3.*doesn't match a supported version")


# ── 색상 정의 ──────────────────────────────────────────────
GREEN = "\033[0;32m"
YELLOW = "\033[1;33m"
BLUE = "\033[0;34m"
CYAN = "\033[0;36m"
RED = "\033[0;31m"
DIM = "\033[2m"
BOLD = "\033[1m"
NC = "\033[0m"

# ── readline 멀티바이트(한글) 지원 설정 ────────────────────
# 8bit 문자 입출력 및 메타키 변환 비활성화
readline.parse_and_bind("set input-meta on")
readline.parse_and_bind("set output-meta on")
readline.parse_and_bind("set convert-meta off")


def _rl_prompt(text, color=GREEN):
    """readline용 프롬프트 문자열 생성.

    ANSI 이스케이프 시퀀스를 \\001(RL_PROMPT_START_IGNORE)과
    \\002(RL_PROMPT_END_IGNORE)로 감싸서 readline이 비가시 문자로
    인식하게 한다. 이를 통해 커서 위치 계산이 정확해지고
    Backspace 시 한글이 깨지는 문제를 방지한다.
    """
    return f"\001{color}\002{text}\001{NC}\002 "


def parse_args():
    """CLI 인수 파싱."""
    parser = argparse.ArgumentParser(
        description="langchain-caesar 기반 대화형 챗봇 CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
예시:
  %(prog)s
  %(prog)s my-session --text "안녕하세요"
  %(prog)s --workspace-id ws-abc123 --text "AWS 보안 모범 사례"
  %(prog)s --workspace-id ws-abc123 --retrieve-only --text "검색 쿼리"
  %(prog)s --aws-profile genai-general
""",
    )

    parser.add_argument(
        "session_id",
        nargs="?",
        default=None,
        help="세션 ID (기본값: 자동 생성)",
    )

    # 연결 설정 (우선순위: UI URL > 직접 지정 > CloudFormation)
    conn = parser.add_argument_group("연결 설정")
    conn.add_argument(
        "--user-interface-url",
        default=None,
        help="프론트엔드 도메인 URL (aws-exports.json 자동 조회, "
             "기본값: USER_INTERFACE_DOMAIN_NAME 환경변수)",
    )
    conn.add_argument(
        "--prefix",
        default="",
        help="CloudFormation 스택 접두사 (기본값: 빈 문자열)",
    )
    conn.add_argument(
        "--stack-name",
        default=None,
        help="CloudFormation 스택 이름 (기본값: AxOnMasteryStack)",
    )
    conn.add_argument(
        "--region",
        default=None,
        help="AWS 리전 (기본값: ap-northeast-2 또는 AWS_REGION 환경변수)",
    )
    conn.add_argument(
        "--aws-profile",
        default=None,
        help="AWS 프로필 이름 (기본값: 없음, 기본 자격증명 사용)",
    )

    # 엔드포인트 직접 지정 (CloudFormation 조회 생략)
    direct = parser.add_argument_group("직접 엔드포인트 지정 (CloudFormation 조회 생략)")
    direct.add_argument(
        "--graphql-endpoint",
        default=None,
        help="AppSync GraphQL 엔드포인트 URL",
    )
    direct.add_argument(
        "--user-pool-id",
        default=None,
        help="Cognito User Pool ID",
    )
    direct.add_argument(
        "--client-id",
        default=None,
        help="Cognito App Client ID",
    )

    # 인증
    auth = parser.add_argument_group("인증")
    auth.add_argument(
        "--username",
        default=None,
        help="Cognito 사용자명 (기본값: COGNITO_USERNAME 환경변수 또는 프롬프트)",
    )
    auth.add_argument(
        "--password",
        default=None,
        help="Cognito 비밀번호 (기본값: COGNITO_PASSWORD 환경변수 또는 프롬프트)",
    )

    # 모델 설정
    model = parser.add_argument_group("모델 설정")
    model.add_argument(
        "--model-name",
        default="us.anthropic.claude-sonnet-4-5-20250929-v1:0",
        help="모델 이름 (기본값: Claude Sonnet 4.5)",
    )
    model.add_argument(
        "--provider",
        default="bedrock",
        help="모델 제공자 (기본값: bedrock)",
    )
    model.add_argument(
        "--max-tokens",
        type=int,
        default=4096,
        help="최대 토큰 수 (기본값: 4096)",
    )
    model.add_argument(
        "--temperature",
        type=float,
        default=0.7,
        help="Temperature (기본값: 0.7)",
    )
    model.add_argument(
        "--top-p",
        type=float,
        default=0.9,
        help="Top-P (기본값: 0.9)",
    )
    model.add_argument(
        "--timeout",
        type=float,
        default=120,
        help="응답 타임아웃 초 (기본값: 120)",
    )

    # 채팅 모드 설정
    chat = parser.add_argument_group("채팅 설정")
    chat.add_argument(
        "--text",
        default=None,
        help="첫 번째 메시지 텍스트 (없으면 대화형 입력)",
    )
    chat.add_argument(
        "--workspace-id",
        default=None,
        help="RAG 워크스페이스 ID (선택사항)",
    )
    chat.add_argument(
        "--no-streaming",
        action="store_true",
        help="스트리밍 비활성화 (전체 응답 수신 후 출력)",
    )
    chat.add_argument(
        "--retrieve-only",
        action="store_true",
        help="시맨틱 검색만 수행 (채팅 없이, --workspace-id 필수)",
    )

    return parser.parse_args()


def get_credentials(args):
    """사용자 인증 정보를 환경변수, CLI 인수, 또는 프롬프트에서 가져옴."""
    username = args.username or os.environ.get("COGNITO_USERNAME")
    password = args.password or os.environ.get("COGNITO_PASSWORD")

    if not username:
        try:
            username = input("Cognito Username: ")
        except (EOFError, KeyboardInterrupt):
            print()
            sys.exit(1)

    if not password:
        try:
            password = getpass.getpass("Password: ")
        except (EOFError, KeyboardInterrupt):
            print()
            sys.exit(1)

    if not username or not password:
        print(f"{RED}Error: 사용자명과 비밀번호가 필요합니다.{NC}")
        sys.exit(1)

    return username, password


def _fetch_config_from_ui_url(ui_url):
    """프론트엔드 도메인 URL에서 aws-exports.json을 가져와 연결 정보를 반환한다.

    Returns:
        (graphql_endpoint, user_pool_id, client_id, region) 튜플.
        실패 시 예외를 발생시킨다.
    """
    url = ui_url.rstrip("/")
    if not url.startswith("http"):
        url = f"https://{url}"
    exports_url = f"{url}/aws-exports.json"

    print(f"{YELLOW}프론트엔드에서 설정 조회 중: {exports_url}{NC}")
    req = urllib.request.Request(
        exports_url,
        headers={"Cache-Control": "no-cache", "Pragma": "no-cache"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode())

    graphql_endpoint = data.get("aws_appsync_graphqlEndpoint")
    user_pool_id = data.get("aws_user_pools_id")
    client_id = data.get("aws_user_pools_web_client_id")
    region = data.get("aws_appsync_region") or data.get("aws_project_region")

    if not all([graphql_endpoint, user_pool_id, client_id]):
        raise ValueError(
            "aws-exports.json에 필수 필드가 누락되었습니다: "
            f"graphqlEndpoint={graphql_endpoint}, "
            f"userPoolId={user_pool_id}, "
            f"clientId={client_id}"
        )

    return graphql_endpoint, user_pool_id, client_id, region


def create_client(args, username, password):
    """CaesarClient 인스턴스 생성.

    우선순위:
      1. --user-interface-url / USER_INTERFACE_DOMAIN_NAME → aws-exports.json 조회
      2. --graphql-endpoint + --user-pool-id + --client-id → 직접 지정
      3. CloudFormation 스택 조회 (기본)
    """
    from pycaesar import CaesarClient

    region = args.region or os.environ.get("AWS_REGION", "ap-northeast-2")
    stack_name = args.stack_name or os.environ.get("STACK_NAME", "AxOnMasteryStack")

    kwargs = {
        "username": username,
        "password": password,
    }

    if args.aws_profile:
        kwargs["aws_profile"] = args.aws_profile

    # 우선순위 1: 프론트엔드 UI URL에서 aws-exports.json 조회
    ui_url = args.user_interface_url or os.environ.get("USER_INTERFACE_DOMAIN_NAME")
    if ui_url:
        gql, pool_id, cid, fetched_region = _fetch_config_from_ui_url(ui_url)
        kwargs["graphql_endpoint"] = gql
        kwargs["user_pool_id"] = pool_id
        kwargs["client_id"] = cid
        kwargs["region"] = args.region or fetched_region or region

    # 우선순위 2: 엔드포인트 직접 지정
    elif args.graphql_endpoint and args.user_pool_id and args.client_id:
        kwargs["graphql_endpoint"] = args.graphql_endpoint
        kwargs["user_pool_id"] = args.user_pool_id
        kwargs["client_id"] = args.client_id
        kwargs["region"] = region

    # 우선순위 3: CloudFormation 스택 조회
    else:
        kwargs["stack_name"] = stack_name
        kwargs["prefix"] = args.prefix
        kwargs["region"] = region

    print(f"{YELLOW}AX on Mastery에 연결 중...{NC}")
    client = CaesarClient(**kwargs)
    print(f"{GREEN}연결 성공{NC}")
    print(f"  GraphQL endpoint : {client.graphql_endpoint}")
    print()

    return client


def run_retrieve_only(client, args):
    """시맨틱 검색만 수행 (CaesarRetriever 사용)."""
    from langchain_caesar import CaesarRetriever

    if not args.workspace_id:
        print(f"{RED}Error: --retrieve-only 사용 시 --workspace-id가 필수입니다.{NC}")
        sys.exit(1)

    retriever = CaesarRetriever(
        client=client,
        workspace_id=args.workspace_id,
    )

    def do_search(query):
        """검색 실행 및 결과 출력."""
        print(f"{BLUE}검색 중...{NC}")
        docs = retriever.invoke(query)

        if not docs:
            print(f"{YELLOW}검색 결과가 없습니다.{NC}")
            return

        print(f"{GREEN}검색 결과 ({len(docs)}건):{NC}\n")
        for i, doc in enumerate(docs, 1):
            score = doc.metadata.get("score")
            title = doc.metadata.get("title", "")
            source = doc.metadata.get("source", "")
            score_str = f" [{score:.3f}]" if score is not None else ""

            header = f"{CYAN}[{i}]{score_str}{NC}"
            if title:
                header += f" {BOLD}{title}{NC}"
            if source and source != title:
                header += f" {DIM}({source}){NC}"
            print(header)
            print(f"  {doc.page_content[:500]}")
            if len(doc.page_content) > 500:
                print(f"  {DIM}... (truncated){NC}")
            print()

    # --text가 있으면 단일 검색 후 종료
    if args.text:
        do_search(args.text)
        return

    # 대화형 검색 모드
    print(f"{BOLD}{'=' * 50}{NC}")
    print(f"{BOLD} Caesar Retriever (시맨틱 검색){NC}")
    print(f"{BOLD}{'=' * 50}{NC}")
    print()
    print(f"  Workspace: {CYAN}{args.workspace_id}{NC}")
    print()
    print(f"{YELLOW}검색어를 입력하세요. CTRL+C로 종료합니다.{NC}")
    print()

    while True:
        try:
            query = input(_rl_prompt("Search:")).strip()
            if not query:
                continue
            do_search(query)
        except (EOFError, KeyboardInterrupt):
            print(f"\n{YELLOW}종료합니다.{NC}")
            print(f"{GREEN}Bye!{NC}")
            break


def show_workspace_menu(client):
    """workspace 목록을 표시하고 사용자 선택을 반환한다.

    Returns:
        (workspace_id, workspace_name) 튜플.
        일반 질의 선택 시 (None, None).
    """
    print(f"{YELLOW}워크스페이스 목록을 불러오는 중...{NC}")
    try:
        workspaces = client.list_workspaces()
    except Exception as e:
        print(f"{RED}Error: 워크스페이스 목록 조회 실패 - {e}{NC}")
        return None, None

    if not workspaces:
        print(f"{YELLOW}등록된 워크스페이스가 없습니다. 일반 질의 모드로 진행합니다.{NC}")
        print()
        return None, None

    print()
    print(f"{BOLD}RAG Workspaces:{NC}")
    print(f"  {DIM}[0]{NC} 일반 질의 (workspace 없음)")
    for i, ws in enumerate(workspaces, 1):
        docs = ws.documents if ws.documents is not None else "-"
        status = ws.status or ""
        status_str = f"  {DIM}{status}{NC}" if status else ""
        print(
            f"  {CYAN}[{i}]{NC} {ws.name}"
            f"  {DIM}{ws.engine}  {docs} docs{NC}"
            f"{status_str}"
        )
    print()

    while True:
        try:
            choice = input(
                _rl_prompt(f"번호 선택 (0-{len(workspaces)}):", YELLOW)
            ).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return None, None

        if not choice:
            continue
        try:
            idx = int(choice)
        except ValueError:
            print(f"{RED}숫자를 입력해 주세요.{NC}")
            continue
        if idx == 0:
            return None, None
        if 1 <= idx <= len(workspaces):
            ws = workspaces[idx - 1]
            return ws.id, ws.name
        print(f"{RED}0~{len(workspaces)} 범위의 번호를 입력해 주세요.{NC}")


def _show_help():
    """사용 가능한 슬래시 커맨드 안내."""
    print()
    print(f"{BOLD}사용 가능한 커맨드:{NC}")
    print(f"  {CYAN}/ws{NC}       워크스페이스 목록 표시 및 선택")
    print(f"  {CYAN}/ws off{NC}   워크스페이스 해제 (일반 질의로 복귀)")
    print(f"  {CYAN}/clear{NC}    대화 기록 초기화 (새 세션 시작)")
    print(f"  {CYAN}/help{NC}     이 도움말 표시")
    print()


def run_chat(client, args):
    """대화형 채팅 모드 (pycaesar chat/chat_stream 사용)."""
    session_id = args.session_id or f"session-{uuid.uuid4().hex[:12]}"
    streaming = not args.no_streaming

    def _reset_session():
        """새 세션 ID를 생성하여 대화 기록을 초기화한다."""
        nonlocal session_id
        session_id = f"session-{uuid.uuid4().hex[:12]}"
        return session_id

    # 현재 활성 workspace (동적으로 변경 가능)
    current_ws_id = args.workspace_id
    current_ws_name = None

    # --workspace-id가 지정되지 않았으면 시작 시 메뉴 표시
    if not current_ws_id:
        current_ws_id, current_ws_name = show_workspace_menu(client)
    else:
        # 이름을 조회 (프롬프트 표시용)
        try:
            ws = client.get_workspace(current_ws_id)
            if ws:
                current_ws_name = ws.name
        except Exception:
            pass

    def _prompt():
        """현재 workspace 상태에 따른 프롬프트 생성."""
        if current_ws_name:
            return _rl_prompt(f"You ({current_ws_name}):")
        if current_ws_id:
            return _rl_prompt(f"You ({current_ws_id}):")
        return _rl_prompt("You:")

    def _print_ws_status():
        """현재 workspace 상태 출력."""
        if current_ws_id:
            label = current_ws_name or current_ws_id
            print(f"  Workspace: {CYAN}{label}{NC} ({current_ws_id})")
        else:
            print(f"  Workspace: {DIM}없음 (일반 질의){NC}")

    def _print_citations(metadata):
        """응답 메타데이터에서 출처 문서 목록을 표시한다."""
        if not metadata or "documents" not in metadata:
            return
        docs = metadata["documents"]
        if not docs:
            return

        # 페이지 정보가 있는 항목만 필터링 + 중복 제거
        seen = set()
        unique_docs = []
        for doc in docs:
            meta = doc.get("metadata", {})
            path = meta.get("path") or meta.get("title") or "unknown"
            ps = meta.get("page_start")
            pe = meta.get("page_end")
            # 페이지 정보가 없는 항목은 페이지 있는 항목과 중복이므로 제외
            if ps is None and pe is None:
                continue
            key = (path, ps, pe)
            if key not in seen:
                seen.add(key)
                unique_docs.append((path, ps, pe, meta.get("score")))

        print(f"{DIM}{'─' * 40}{NC}")
        print(f"{BOLD}📎 출처:{NC}")
        for i, (path, ps, pe, score) in enumerate(unique_docs, 1):
            page_info = ""
            if ps is not None and pe is not None:
                if ps == pe:
                    page_info = f", p{ps}"
                else:
                    page_info = f", p{ps}-p{pe}"
            elif ps is not None:
                page_info = f", p{ps}"
            score_str = f"  {DIM}(score: {score:.3f}){NC}" if score is not None else ""
            print(f"  {CYAN}[{i}]{NC} {path}{page_info}{score_str}")
        print()

    def send_message(text):
        """메시지 전송 및 응답 출력."""
        print(f"{BLUE}전송 중...{NC}")
        metadata = None

        if streaming:
            print()
            stream = client.chat_stream(
                text=text,
                model=args.model_name,
                provider=args.provider,
                session_id=session_id,
                workspace_id=current_ws_id,
                max_tokens=args.max_tokens,
                temperature=args.temperature,
                top_p=args.top_p,
                timeout=args.timeout,
            )
            for chunk in stream:
                print(chunk, end="", flush=True)
            print()
            metadata = stream.metadata
        else:
            response = client.chat(
                text=text,
                model=args.model_name,
                provider=args.provider,
                session_id=session_id,
                workspace_id=current_ws_id,
                streaming=False,
                max_tokens=args.max_tokens,
                temperature=args.temperature,
                top_p=args.top_p,
                timeout=args.timeout,
            )
            print(f"\n{response.content}")
            metadata = response.metadata

        print(f"{DIM}--- end of response ---{NC}")
        # workspace 활성 시 출처 표시
        if current_ws_id and metadata:
            _print_citations(metadata)
        else:
            print()

    # 대화형 모드 시작
    print()
    print(f"{BOLD}{'=' * 50}{NC}")
    print(f"{BOLD} Caesar Chatbot (langchain-caesar){NC}")
    print(f"{BOLD}{'=' * 50}{NC}")
    print()
    print(f"  Session  : {CYAN}{session_id}{NC}")
    print(f"  Model    : {CYAN}{args.model_name}{NC}")
    print(f"  Provider : {CYAN}{args.provider}{NC}")
    _print_ws_status()
    print(f"  Streaming: {CYAN}{'on' if streaming else 'off'}{NC}")
    print()
    print(f"{YELLOW}메시지를 입력하고 Enter를 누르세요.{NC}")
    print(f"{YELLOW}/ws: 워크스페이스 변경  /ws off: 해제  /clear: 대화 초기화  /help: 도움말{NC}")
    print(f"{YELLOW}CTRL+C로 종료합니다.{NC}")
    print()

    # 초기 텍스트가 있으면 바로 전송
    if args.text:
        print(f"{GREEN}You:{NC} {args.text}")
        try:
            send_message(args.text)
        except Exception as e:
            print(f"{RED}Error: {e}{NC}\n")

    # 대화형 루프
    while True:
        try:
            text = input(_prompt()).strip()
            if not text:
                continue

            # 슬래시 커맨드 처리
            if text.lower() == "/help":
                _show_help()
                continue

            if text.lower() == "/clear":
                new_sid = _reset_session()
                print(f"{GREEN}대화 기록이 초기화되었습니다.{NC}")
                print(f"  새 세션: {CYAN}{new_sid}{NC}\n")
                continue

            if text.lower() == "/ws off":
                current_ws_id = None
                current_ws_name = None
                new_sid = _reset_session()
                print(f"{GREEN}워크스페이스가 해제되었습니다. 일반 질의 모드입니다.{NC}")
                print(f"  새 세션: {CYAN}{new_sid}{NC}\n")
                continue

            if text.lower() == "/ws":
                ws_id, ws_name = show_workspace_menu(client)
                current_ws_id = ws_id
                current_ws_name = ws_name
                new_sid = _reset_session()
                if current_ws_id:
                    print(
                        f"{GREEN}워크스페이스 변경: "
                        f"{CYAN}{current_ws_name or current_ws_id}{NC}"
                    )
                else:
                    print(f"{GREEN}일반 질의 모드입니다.{NC}")
                print(f"  새 세션: {CYAN}{new_sid}{NC}\n")
                continue

            send_message(text)
        except (EOFError, KeyboardInterrupt):
            print(f"\n{YELLOW}종료합니다.{NC}")
            print(f"{GREEN}Bye!{NC}")
            break
        except Exception as e:
            print(f"{RED}Error: {e}{NC}\n")


def main():
    args = parse_args()

    # 인증 정보 가져오기
    username, password = get_credentials(args)

    # CaesarClient 생성
    try:
        client = create_client(args, username, password)
    except Exception as e:
        print(f"{RED}Error: 연결 실패 - {e}{NC}")
        sys.exit(1)

    # 모드 선택: 시맨틱 검색만 vs 채팅
    if args.retrieve_only:
        run_retrieve_only(client, args)
    else:
        run_chat(client, args)


if __name__ == "__main__":
    main()
