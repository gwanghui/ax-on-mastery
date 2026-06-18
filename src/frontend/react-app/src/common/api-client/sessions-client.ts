import { generateClient } from "aws-amplify/api";
import { GraphQLQuery, GraphQLResult } from "@aws-amplify/api";
import {
  listSessions,
  getSession,
  getUploadFileURL,
  getFileURL,
} from "../../graphql/queries";
import { deleteSession, deleteUserSessions } from "../../graphql/mutations";
import {
  ListSessionsQuery,
  GetSessionQuery,
  DeleteSessionMutation,
  DeleteUserSessionsMutation,
  GetUploadFileURLQuery,
  GetFileURLQuery,
} from "../../API";

const client = generateClient();

export class SessionsClient {
  async getFileUploadSignedUrl(
    fileName: string
  ): Promise<GraphQLResult<GraphQLQuery<GetUploadFileURLQuery>>> {
    const result = client.graphql<GraphQLQuery<GetUploadFileURLQuery>>({
      query: getUploadFileURL,
      variables: {
        input: {
          fileName,
        },
      },
    });
    return result;
  }

  async getFileSignedUrl(
    fileName: string
  ): Promise<GraphQLResult<GraphQLQuery<GetFileURLQuery>>> {
    // fileName이 undefined이거나 빈 문자열인 경우 에러 방지
    if (!fileName) {
      console.error("getFileSignedUrl called with empty fileName");
      throw new Error("fileName is required");
    }
    const result = client.graphql<GraphQLQuery<GetFileURLQuery>>({
      query: getFileURL,
      variables: {
        fileName,
      },
    });
    return result;
  }

  async getSessions(): Promise<GraphQLResult<GraphQLQuery<ListSessionsQuery>>> {
    const result = await client.graphql<GraphQLQuery<ListSessionsQuery>>({
      query: listSessions,
    });
    return result;
  }

  async getSession(
    sessionId: string
  ): Promise<GraphQLResult<GraphQLQuery<GetSessionQuery>>> {
    const result = await client.graphql<GraphQLQuery<GetSessionQuery>>({
      query: getSession,
      variables: {
        id: sessionId,
      },
    });
    return result;
  }

  async deleteSession(
    sessionId: string
  ): Promise<GraphQLResult<GraphQLQuery<DeleteSessionMutation>>> {
    const result = await client.graphql<GraphQLQuery<DeleteSessionMutation>>({
      query: deleteSession,
      variables: {
        id: sessionId,
      },
    });
    return result;
  }

  async deleteSessions(): Promise<
    GraphQLResult<GraphQLQuery<DeleteUserSessionsMutation>>
  > {
    const result = await client.graphql<GraphQLQuery<DeleteUserSessionsMutation>>({
      query: deleteUserSessions,
    });
    return result;
  }
}
