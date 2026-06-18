import { GraphQLResult } from "@aws-amplify/api";
import { generateClient } from "aws-amplify/api";
import * as queries from "../../graphql/queries";
import * as mutations from "../../graphql/mutations";
import {
  AgentCard,
  AgentSubscription,
  RegisterAgentCardInput,
  ListAgentCardsQuery,
  GetAgentCardQuery,
  RegisterAgentCardMutation,
  DeleteAgentCardMutation,
  SubscribeToAgentMutation,
  ApproveSubscriptionMutation,
  RevokeSubscriptionMutation,
  ListMySubscriptionsQuery,
  ListPendingSubscriptionsQuery,
} from "../../API";

const client = generateClient();

export class AgentCatalogClient {
  async listCards(status?: string, deploymentType?: string): Promise<AgentCard[]> {
    const result = (await client.graphql({
      query: queries.listAgentCards,
      variables: { status, deploymentType },
    })) as GraphQLResult<ListAgentCardsQuery>;
    return result.data?.listAgentCards ?? [];
  }

  async getCard(agentCardId: string): Promise<AgentCard | null> {
    const result = (await client.graphql({
      query: queries.getAgentCard,
      variables: { agentCardId },
    })) as GraphQLResult<GetAgentCardQuery>;
    return result.data?.getAgentCard ?? null;
  }

  async registerCard(input: RegisterAgentCardInput): Promise<AgentCard> {
    const result = (await client.graphql({
      query: mutations.registerAgentCard,
      variables: { input },
    })) as GraphQLResult<RegisterAgentCardMutation>;
    return result.data!.registerAgentCard;
  }

  async deleteCard(agentCardId: string): Promise<boolean> {
    const result = (await client.graphql({
      query: mutations.deleteAgentCard,
      variables: { agentCardId },
    })) as GraphQLResult<DeleteAgentCardMutation>;
    return result.data?.deleteAgentCard ?? false;
  }

  async forceDeleteCard(agentCardId: string): Promise<boolean> {
    const result = (await client.graphql({
      query: mutations.forceDeleteAgentCard,
      variables: { agentCardId },
    })) as GraphQLResult<any>;
    return result.data?.forceDeleteAgentCard ?? false;
  }

  async subscribe(agentCardId: string, reason?: string): Promise<AgentSubscription> {
    const result = (await client.graphql({
      query: mutations.subscribeToAgent,
      variables: { agentCardId, reason },
    })) as GraphQLResult<SubscribeToAgentMutation>;
    return result.data!.subscribeToAgent;
  }

  async approveSubscription(subscriptionId: string): Promise<AgentSubscription> {
    const result = (await client.graphql({
      query: mutations.approveSubscription,
      variables: { subscriptionId },
    })) as GraphQLResult<ApproveSubscriptionMutation>;
    return result.data!.approveSubscription;
  }

  async revokeSubscription(subscriptionId: string): Promise<boolean> {
    const result = (await client.graphql({
      query: mutations.revokeSubscription,
      variables: { subscriptionId },
    })) as GraphQLResult<RevokeSubscriptionMutation>;
    return result.data?.revokeSubscription ?? false;
  }

  async rejectSubscription(subscriptionId: string): Promise<boolean> {
    const result = (await client.graphql({
      query: mutations.rejectSubscription,
      variables: { subscriptionId },
    })) as GraphQLResult<any>;
    return result.data?.rejectSubscription ?? false;
  }

  async listMySubscriptions(): Promise<AgentSubscription[]> {
    const result = (await client.graphql({
      query: queries.listMySubscriptions,
    })) as GraphQLResult<ListMySubscriptionsQuery>;
    return result.data?.listMySubscriptions ?? [];
  }

  async listAllSubscriptions(): Promise<AgentSubscription[]> {
    const result = (await client.graphql({
      query: queries.listAllSubscriptions,
    })) as GraphQLResult<any>;
    return result.data?.listAllSubscriptions ?? [];
  }

  async listPendingSubscriptions(): Promise<AgentSubscription[]> {
    const result = (await client.graphql({
      query: queries.listPendingSubscriptions,
    })) as GraphQLResult<ListPendingSubscriptionsQuery>;
    return result.data?.listPendingSubscriptions ?? [];
  }

  async grantSubscription(userId: string, userEmail: string, agentCardId: string): Promise<AgentSubscription> {
    const result = (await client.graphql({
      query: mutations.grantSubscription,
      variables: { userId, userEmail, agentCardId },
    })) as GraphQLResult<any>;
    return result.data?.grantSubscription;
  }

  async listCognitoUsers(): Promise<any[]> {
    const result = (await client.graphql({
      query: queries.listCognitoUsers,
    })) as GraphQLResult<any>;
    return result.data?.listCognitoUsers ?? [];
  }

  async listAllAgentTeams(): Promise<any[]> {
    const result = (await client.graphql({
      query: queries.listAllAgentTeams,
    })) as GraphQLResult<any>;
    return result.data?.listAllAgentTeams ?? [];
  }
}
