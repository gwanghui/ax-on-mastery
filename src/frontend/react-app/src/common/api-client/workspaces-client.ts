import { generateClient } from "aws-amplify/api";
import { GraphQLQuery, GraphQLResult } from "@aws-amplify/api";
import { listWorkspaces, getWorkspace } from "../../graphql/queries";
import {
  createAuroraWorkspace,
  createKendraWorkspace,
  createOpenSearchWorkspace,
  createBedrockKBWorkspace,
  deleteWorkspace,
  createWorkspaceAgenticRag,
  deleteWorkspaceAgenticRag,
} from "../../graphql/mutations";
import {
  ListWorkspacesQuery,
  GetWorkspaceQuery,
  CreateAuroraWorkspaceMutation,
  CreateKendraWorkspaceMutation,
  CreateOpenSearchWorkspaceMutation,
  DeleteWorkspaceMutation,
  CreateBedrockKBWorkspaceMutation,
  CreateWorkspaceAgenticRagMutation,
  DeleteWorkspaceAgenticRagMutation,
  KeyValueInput,
  VectorSearchParametersInput,
} from "../../API";

const client = generateClient();

export class WorkspacesClient {
  async getWorkspaces(): Promise<
    GraphQLResult<GraphQLQuery<ListWorkspacesQuery>>
  > {
    const result = await client.graphql<GraphQLQuery<ListWorkspacesQuery>>({
      query: listWorkspaces,
    });
    return result;
  }

  async getWorkspace(
    workspaceId: string
  ): Promise<GraphQLResult<GraphQLQuery<GetWorkspaceQuery>>> {
    const result = await client.graphql<GraphQLQuery<GetWorkspaceQuery>>({
      query: getWorkspace,
      variables: {
        workspaceId: workspaceId,
      },
    });
    return result;
  }

  async deleteWorkspace(
    workspaceId: string
  ): Promise<GraphQLResult<GraphQLQuery<DeleteWorkspaceMutation>>> {
    const result = await client.graphql<GraphQLQuery<DeleteWorkspaceMutation>>({
      query: deleteWorkspace,
      variables: {
        workspaceId: workspaceId,
      },
    });
    return result;
  }

  async createWorkspaceAgenticRag(
    workspaceId: string
  ): Promise<GraphQLResult<GraphQLQuery<CreateWorkspaceAgenticRagMutation>>> {
    const result = await client.graphql<GraphQLQuery<CreateWorkspaceAgenticRagMutation>>({
      query: createWorkspaceAgenticRag,
      variables: { workspaceId },
    });
    return result;
  }

  async deleteWorkspaceAgenticRag(
    workspaceId: string
  ): Promise<GraphQLResult<GraphQLQuery<DeleteWorkspaceAgenticRagMutation>>> {
    const result = await client.graphql<GraphQLQuery<DeleteWorkspaceAgenticRagMutation>>({
      query: deleteWorkspaceAgenticRag,
      variables: { workspaceId },
    });
    return result;
  }

  async createAuroraWorkspace(params: {
    name: string;
    embeddingsModelProvider: string;
    embeddingsModelName: string;
    crossEncoderModelProvider?: string;
    crossEncoderModelName?: string;
    languages: string[];
    metric: string;
    index: boolean;
    hybridSearch: boolean;
    chunkingStrategy: string;
    chunkSize: number;
    chunkOverlap: number;
    useCustomLoaders: boolean;
  }): Promise<GraphQLResult<GraphQLQuery<CreateAuroraWorkspaceMutation>>> {
    const result = client.graphql<GraphQLQuery<CreateAuroraWorkspaceMutation>>({
      query: createAuroraWorkspace,
      variables: {
        input: { ...params, kind: "aurora" },
      },
    });
    return result;
  }

  async createOpenSearchWorkspace(params: {
    name: string;
    chunkingStrategy: string;
    chunkingStrategyParameters: Array<KeyValueInput>;
    parsingStrategy: string;
    parsingStrategyParameters: Array<KeyValueInput>;
    embeddingsModelProvider: string;
    embeddingsModelName: string;
    crossEncoderModelProvider?: string;
    crossEncoderModelName?: string;
    languages: string[];
    vectorSearchParameters: VectorSearchParametersInput;
    advancedRag: boolean;
    hybridSearch: boolean;
    useCustomLoaders: boolean;
    extractMetadata: boolean;
  }): Promise<GraphQLResult<GraphQLQuery<CreateOpenSearchWorkspaceMutation>>> {
    const result = client.graphql<GraphQLQuery<CreateOpenSearchWorkspaceMutation>>(
      {
        query: createOpenSearchWorkspace,
        variables: {
          input: { ...params, kind: "aoss" },
        },
      }
    );
    return result;
  }

  async createKendraWorkspace(params: {
    name: string;
    kendraIndexId: string;
    useAllData: boolean;
  }): Promise<GraphQLResult<GraphQLQuery<CreateKendraWorkspaceMutation>>> {
    const result = client.graphql<GraphQLQuery<CreateKendraWorkspaceMutation>>({
      query: createKendraWorkspace,
      variables: {
        input: { ...params, kind: "kendra" },
      },
    });
    return result;
  }

  async createBedrockKBWorkspace(params: {
    name: string;
    knowledgeBaseId: string;
    hybridSearch: boolean;
  }): Promise<GraphQLResult<GraphQLQuery<CreateBedrockKBWorkspaceMutation>>> {
    const result = client.graphql<GraphQLQuery<CreateBedrockKBWorkspaceMutation>>({
      query: createBedrockKBWorkspace,
      variables: {
        input: { ...params, kind: "bedrock_kb" },
      },
    });
    return result;
  }
}
