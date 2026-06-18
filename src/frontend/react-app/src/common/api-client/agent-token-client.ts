import { GraphQLResult } from "@aws-amplify/api";
import { generateClient } from "aws-amplify/api";
import { fetchAuthSession } from "aws-amplify/auth";
import * as queries from "../../graphql/queries";
import {
  AgentTokenEndpoints,
  ActiveTokenInfo,
  GetAgentTokenEndpointsQuery,
  ListMyActiveTokensQuery,
} from "../../API";

const client = generateClient();

export interface IssuedToken {
  accessToken: string;
  tokenType: string;
  expiresIn: number;
  exp: number; // epoch seconds
  iat: number;
  jti: string;
  agentCardId: string;
  subscriptionId?: string;
  scope?: string;
}

// JWT payload만 base64url 디코드 (jti/exp 추출용, 서명 검증 아님)
function decodeJwtPayload(jwt: string): Record<string, unknown> {
  const parts = jwt.split(".");
  if (parts.length !== 3) throw new Error("Invalid JWT format");
  const b64 = parts[1].replace(/-/g, "+").replace(/_/g, "/");
  const pad = b64.length % 4 === 0 ? "" : "=".repeat(4 - (b64.length % 4));
  const json = atob(b64 + pad);
  return JSON.parse(json);
}

export class AgentTokenClient {
  private _endpointsCache?: AgentTokenEndpoints;

  /** /oauth/token, /oauth/revoke, /.well-known/jwks.json 엔드포인트를 반환 (캐시됨) */
  async getEndpoints(): Promise<AgentTokenEndpoints> {
    if (this._endpointsCache) return this._endpointsCache;
    const result = (await client.graphql({
      query: queries.getAgentTokenEndpoints,
    })) as GraphQLResult<GetAgentTokenEndpointsQuery>;
    const data = result.data?.getAgentTokenEndpoints;
    if (!data) throw new Error("getAgentTokenEndpoints returned null");
    this._endpointsCache = data;
    return data;
  }

  /** Cognito ID 토큰을 얻어 /oauth/token에 agent_subscription grant 요청 */
  async issueToken(agentCardId: string): Promise<IssuedToken> {
    const endpoints = await this.getEndpoints();
    const session = await fetchAuthSession();
    const idToken = session.tokens?.idToken?.toString();
    if (!idToken) throw new Error("Cognito ID token not available");

    const body = new URLSearchParams({
      grant_type: "agent_subscription",
      audience: agentCardId,
    }).toString();

    const resp = await fetch(endpoints.tokenEndpoint, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${idToken}`,
        "Content-Type": "application/x-www-form-urlencoded",
      },
      body,
    });

    if (!resp.ok) {
      const text = await resp.text();
      let detail = text;
      try {
        const j = JSON.parse(text);
        detail = j.error_description || j.error || text;
      } catch {
        // plain text
      }
      throw new Error(`HTTP ${resp.status}: ${detail}`);
    }

    const data = await resp.json();
    const accessToken: string = data.access_token;
    const payload = decodeJwtPayload(accessToken);

    return {
      accessToken,
      tokenType: data.token_type || "Bearer",
      expiresIn: Number(data.expires_in || 0),
      exp: Number(payload["exp"] || 0),
      iat: Number(payload["iat"] || 0),
      jti: String(payload["jti"] || ""),
      agentCardId: String(payload["aud"] || agentCardId),
      subscriptionId: String(payload["subscription_id"] || "") || undefined,
      scope: String(payload["scope"] || "") || undefined,
    };
  }

  /** RFC 7009 해지 — 성공/실패 모두 200 */
  async revokeToken(jwt: string): Promise<void> {
    const endpoints = await this.getEndpoints();
    const session = await fetchAuthSession();
    const idToken = session.tokens?.idToken?.toString();
    if (!idToken) throw new Error("Cognito ID token not available");

    const body = new URLSearchParams({
      token: jwt,
      token_type_hint: "access_token",
    }).toString();

    const resp = await fetch(endpoints.revocationEndpoint, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${idToken}`,
        "Content-Type": "application/x-www-form-urlencoded",
      },
      body,
    });

    if (!resp.ok) {
      throw new Error(`Revoke failed: HTTP ${resp.status}`);
    }
  }

  /** 내 활성 JWT 목록 (미만료 jti만) */
  async listMyActiveTokens(agentCardId?: string): Promise<ActiveTokenInfo[]> {
    const result = (await client.graphql({
      query: queries.listMyActiveTokens,
      variables: agentCardId ? { agentCardId } : {},
    })) as GraphQLResult<ListMyActiveTokensQuery>;
    return result.data?.listMyActiveTokens ?? [];
  }
}
