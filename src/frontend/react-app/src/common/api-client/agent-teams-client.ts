import { GraphQLResult } from "@aws-amplify/api";
import { generateClient } from "aws-amplify/api";
import * as queries from "../../graphql/queries";
import * as mutations from "../../graphql/mutations";
import {
  AgentTeam,
  CreateAgentTeamInput,
  InvokeAgentTeamInput,
  InvokeAgentTeamResponse,
  ListAgentTeamsQuery,
  GetAgentTeamQuery,
  CreateAgentTeamMutation,
  DeleteAgentTeamMutation,
  UpdateAgentTeamPromptMutation,
  InvokeAgentTeamMutation,
} from "../../API";

const client = generateClient();

export class AgentTeamsClient {
  async listTeams(): Promise<AgentTeam[]> {
    const result = (await client.graphql({
      query: queries.listAgentTeams,
    })) as GraphQLResult<ListAgentTeamsQuery>;
    return result.data?.listAgentTeams ?? [];
  }

  async getTeam(teamId: string): Promise<AgentTeam | null> {
    const result = (await client.graphql({
      query: queries.getAgentTeam,
      variables: { teamId },
    })) as GraphQLResult<GetAgentTeamQuery>;
    return result.data?.getAgentTeam ?? null;
  }

  async createTeam(input: CreateAgentTeamInput): Promise<AgentTeam> {
    const result = (await client.graphql({
      query: mutations.createAgentTeam,
      variables: { input },
    })) as GraphQLResult<CreateAgentTeamMutation>;
    return result.data!.createAgentTeam;
  }

  async deleteTeam(teamId: string): Promise<boolean> {
    const result = (await client.graphql({
      query: mutations.deleteAgentTeam,
      variables: { teamId },
    })) as GraphQLResult<DeleteAgentTeamMutation>;
    return result.data?.deleteAgentTeam ?? false;
  }

  async updatePrompt(teamId: string, systemPrompt: string): Promise<AgentTeam> {
    const result = (await client.graphql({
      query: mutations.updateAgentTeamPrompt,
      variables: { teamId, systemPrompt },
    })) as GraphQLResult<UpdateAgentTeamPromptMutation>;
    return result.data!.updateAgentTeamPrompt;
  }

  async invokeTeam(input: InvokeAgentTeamInput): Promise<InvokeAgentTeamResponse> {
    const result = (await client.graphql({
      query: mutations.invokeAgentTeam,
      variables: { input },
    })) as GraphQLResult<InvokeAgentTeamMutation>;
    return result.data!.invokeAgentTeam;
  }
}
