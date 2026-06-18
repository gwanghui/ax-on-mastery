import { generateClient } from "aws-amplify/api";
import { GraphQLQuery, GraphQLResult } from "@aws-amplify/api";
import { listAgents, getAgent, getAgentDeploymentStatus, listAgentVersions, getAgentSource } from "../../graphql/queries";
import { uploadAgent, updateAgent, deleteAgent, saveAgentSource, deployAgentSource } from "../../graphql/mutations";
import {
  ListAgentsQuery,
  GetAgentQuery,
  GetAgentDeploymentStatusQuery,
  ListAgentVersionsQuery,
  UploadAgentMutation,
  UpdateAgentMutation,
  DeleteAgentMutation,
  SaveAgentSourceMutation,
  DeployAgentSourceMutation,
  GetAgentSourceQuery,
  SaveAgentSourceInput,
  DeployAgentSourceInput,
} from "../../API";

const client = generateClient();

export class AgentsClient {
  async getAgents(): Promise<GraphQLResult<GraphQLQuery<ListAgentsQuery>>> {
    const result = await client.graphql<GraphQLQuery<ListAgentsQuery>>({
      query: listAgents,
    });

    return result;
  }

  async getAgent(
    agentId: string
  ): Promise<GraphQLResult<GraphQLQuery<GetAgentQuery>>> {
    const result = await client.graphql<GraphQLQuery<GetAgentQuery>>({
      query: getAgent,
      variables: {
        agentId: agentId,
      },
    });
    return result;
  }

  async getAgentDeploymentStatus(
    agentId: string
  ): Promise<GraphQLResult<GraphQLQuery<GetAgentDeploymentStatusQuery>>> {
    const result = await client.graphql<GraphQLQuery<GetAgentDeploymentStatusQuery>>({
      query: getAgentDeploymentStatus,
      variables: {
        agentId: agentId,
      },
    });
    return result;
  }

  async uploadAgent(params: {
    agentName: string;
    description?: string;
    s3Bucket: string;
    s3Key: string;
    deploymentType?: string;
  }): Promise<GraphQLResult<GraphQLQuery<UploadAgentMutation>>> {
    const result = await client.graphql<GraphQLQuery<UploadAgentMutation>>({
      query: uploadAgent,
      variables: {
        input: { ...params },
      },
    });
    return result;
  }

  async updateAgent(params: {
    agentId: string;
    agentName?: string;
    description?: string;
    s3Bucket?: string;
    s3Key?: string;
  }): Promise<GraphQLResult<GraphQLQuery<UpdateAgentMutation>>> {
    const result = await client.graphql<GraphQLQuery<UpdateAgentMutation>>({
      query: updateAgent,
      variables: {
        input: { ...params },
      },
    });
    return result;
  }

  async deleteAgent(
    agentId: string
  ): Promise<GraphQLResult<GraphQLQuery<DeleteAgentMutation>>> {
    const result = await client.graphql<GraphQLQuery<DeleteAgentMutation>>({
      query: deleteAgent,
      variables: {
        agentId: agentId,
      },
    });
    return result;
  }

  async listAgentVersions(
    agentId: string
  ): Promise<GraphQLResult<GraphQLQuery<ListAgentVersionsQuery>>> {
    const result = await client.graphql<GraphQLQuery<ListAgentVersionsQuery>>({
      query: listAgentVersions,
      variables: {
        agentId: agentId,
      },
    });
    return result;
  }

  // --- Agent IDE: Source Code Management ---

  async getAgentSource(
    agentId: string
  ): Promise<GraphQLResult<GraphQLQuery<GetAgentSourceQuery>>> {
    const result = await client.graphql<GraphQLQuery<GetAgentSourceQuery>>({
      query: getAgentSource,
      variables: { agentId },
    });
    return result;
  }

  async saveAgentSource(
    input: SaveAgentSourceInput
  ): Promise<GraphQLResult<GraphQLQuery<SaveAgentSourceMutation>>> {
    const result = await client.graphql<GraphQLQuery<SaveAgentSourceMutation>>({
      query: saveAgentSource,
      variables: { input },
    });
    return result;
  }

  async deployAgentSource(
    input: DeployAgentSourceInput
  ): Promise<GraphQLResult<GraphQLQuery<DeployAgentSourceMutation>>> {
    const result = await client.graphql<GraphQLQuery<DeployAgentSourceMutation>>({
      query: deployAgentSource,
      variables: { input },
    });
    return result;
  }
}
