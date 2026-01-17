import httpx
import xmltodict
import json
import sys
import os
import uvicorn
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from starlette.applications import Starlette
from starlette.requests import Request
#from mcp.server.sse import SseServerTransport
from starlette.routing import Route, Mount
#from starlette.responses import Response


# 0. 환경 변수 로드
load_dotenv()

# .env 파일에서 아이디 가져오기
API_USER_ID = os.getenv("LAW_API_ID")
API_SEARCH_URL = os.getenv("API_SEARCH_URL")
API_SERVICE_URL = os.getenv("API_SERVICE_URL")


# ID가 제대로 로드되었는지 확인
if not API_USER_ID:
    print("Error: .env 파일에 'LAW_API_ID'가 설정되지 않았습니다.")
    sys.exit(1)
    
if not API_SEARCH_URL:
    print("Error: .env 파일에 'API_BASE_URL'가 설정되지 않았습니다.")
    sys.exit(1) 
    
if not API_SERVICE_URL:
    print("Error: .env 파일에 'API_SERVICE_URL'가 설정되지 않았습니다.")
    sys.exit(1) 

# 1. 서버 초기화
mcp = FastMCP("Legal-Defense-Assistant")

# 국가법령정보센터 API 설정



async def fetch_from_api(target: str, query: str, display: int = 3) -> dict:
    """
    국가법령정보센터 API에 비동기 요청을 보내는 헬퍼 함수입니다.
    """
    params = {
        "OC": API_USER_ID,
        "target": target,  # law(법령), prec(판례) 등
        "type": "XML",     # API 기본 반환값이 XML
        "query": query,
        "display": display
    }

    # 비동기 컨텍스트 매니저 사용
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(API_SEARCH_URL, params=params, timeout=10.0)
            response.raise_for_status()
            
            # XML을 파이썬 딕셔너리로 변환
            data = xmltodict.parse(response.content)
            return data
        except httpx.HTTPStatusError as e:
            return {"error": f"HTTP Error: {e.response.status_code}"}
        except Exception as e:
            return {"error": f"Connection Error: {str(e)}"}

# 2. 도구(Tool) 정의: 법령law 검색 (비동기)
@mcp.tool()
async def search_statute(keyword: str) -> str:
    """
    키워드로 대한민국 법령을 검색합니다. (예: '임대차보호법', '형법')
    법령의 목록과 ID를 반환합니다.
    """
    result = await fetch_from_api(target="law", query=keyword, display=5)
    
    # LLM이 읽기 좋게 JSON 문자열로 변환 (한글 깨짐 방지)
    return json.dumps(result, ensure_ascii=False, indent=2)

# 3. 도구(Tool) 정의: 판례prec 검색 (비동기)
@mcp.tool()
async def search_precedent(situation_keyword: str) -> str:
    """
    상황 키워드로 대법원 판례를 검색합니다. (예: '층간소음 손해배상', '권리금 회수 방해')
    유사한 사건의 판결 요지를 찾는 데 사용됩니다.
    """
    result = await fetch_from_api(target="prec", query=situation_keyword, display=5)
    
    return json.dumps(result, ensure_ascii=False, indent=2)

# 4. 도구(Tool) 정의: 상세 내용 조회 (비동기)
@mcp.tool()
async def get_legal_content_detail(target_type: str, id: str) -> str:
    """
    특정 법령이나 판례의 '전문(Full Text)'을 조회합니다.
    Args:
        target_type: 'law' (법령) 또는 'prec' (판례)
        id: 검색 결과에서 얻은 고유 ID (판례일련번호 또는 법령 ID)
    """
    # 상세 조회용 URL은 보통 별도 엔드포인트이거나 파라미터가 다를 수 있으나,
    # 여기서는 예시로 동일 구조를 사용하며 ID 조회를 가정합니다.
    # 실제 API 문서에 따라 'ID' 파라미터를 사용하는 별도 로직이 필요할 수 있습니다.
    
    # 예시: 상세 조회는 별도 URL 패턴을 쓴다고 가정할 때의 구조
    #detail_url = "https://www.law.go.kr" 
    params = {
        "OC": API_USER_ID,
        "target": target_type,
        "ID": id,
        "type": "XML"
    }
    
    async with httpx.AsyncClient() as client:
        resp = await client.get(API_SERVICE_URL, params=params, timeout=10.0)
        data = xmltodict.parse(resp.content)
        return json.dumps(data, ensure_ascii=False, indent=2)


async def handle_sse(request: Request):
    """SSE 연결을 처리하는 엔드포인트"""
    async with mcp.server.create_initialization_context() as init_ctx:
        async with init_ctx.server.create_sse_transport(request.scope, request.receive, request._send) as transport:
            await transport.handle_sse(request)

async def handle_messages(request: Request):
    """클라이언트의 메시지(요청)를 처리하는 엔드포인트"""
    await mcp.server.handle_post_message(request.scope, request.receive, request._send)
    
# Starlette 앱 생성 (이것이 웹 서버가 됩니다)
app = Starlette(
    debug=True,
    routes=[
        Route("/sse", endpoint=handle_sse),
        Route("/messages", endpoint=handle_messages, methods=["POST"]),
    ],
)    

# 5. 서버 실행
if __name__ == "__main__":
    # 로컬 테스트용 (배포 시에는 Docker가 실행함)
    uvicorn.run(app, host="0.0.0.0", port=8000)
