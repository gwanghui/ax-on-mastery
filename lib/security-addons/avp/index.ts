import * as cdk from "aws-cdk-lib";
import { Construct } from 'constructs';
import * as verifiedpermissions from "@cdklabs/cdk-verified-permissions";
import { DeletionProtectionMode } from "@cdklabs/cdk-verified-permissions";

export interface VerifiedPermissionsProps extends cdk.StackProps {
  readonly config: any;
}

export class VerifiedPermissionsStack extends Construct {
  public readonly policyStore: verifiedpermissions.PolicyStore;
  public readonly policyStoreId: string;
  public readonly policyStoreArn: string;

  constructor(scope: Construct, id: string, props: VerifiedPermissionsProps) {
    super(scope, id);

    // Define the schema.
    const schema = {
      OpenDARTAgent: {
        entityTypes: {
          Corporate: {
            shape: {
              type: "Record",
              attributes: {}
            },
            memberOfTypes: []
          },
          Role: {
            shape: {
              type: "Record",
              attributes: {}
            },
            memberOfTypes: []
          },
          User: {
            shape: {
              type: "Record",
              attributes: {}
            },
            memberOfTypes: ["Role"]
          }
        },
        actions: {
          ReadCorporateData: {
            appliesTo: {
              context: {
                type: "Record",
                attributes: {}
              },
              resourceTypes: ["Corporate"],
              principalTypes: ["User"]
            }
          }
        }
      }
    };
    const cedarSchema = {
      cedarJson: JSON.stringify(schema),
    };

    // Create Policy Store with the schema defined above.
    this.policyStore = new verifiedpermissions.PolicyStore(
      this,
      "PolicyStore", {
      schema: cedarSchema,
      validationSettings: {
        mode: verifiedpermissions.ValidationSettingsMode.STRICT,
      },
      deletionProtection: DeletionProtectionMode.DISABLED,
      description: "Policy store for additional authorization controls over LLM applications.",
    });

    // Create a static policy and add it to the policy store.
    const policyStatement = `permit(
  principal,
  action in [OpenDARTAgent::Action::"ReadCorporateData"],
  resource
) when {
  principal in OpenDARTAgent::Role::"admin"
};`;

    const policy = new verifiedpermissions.Policy(
      this,
      "OpenDARTAgentPolicy", {
        policyStore: this.policyStore,
        definition: {
          static: {
            statement: policyStatement,
            description: "Grant ReadCorporateData access to users in admin role.",
          },
        }
      }
    );

    // Export values
    this.policyStoreId = this.policyStore.policyStoreId;
    this.policyStoreArn = this.policyStore.policyStoreArn;

    // Create outputs
    new cdk.CfnOutput(this, "PolicyStoreIdOutput", {
      key: "PolicyStoreId",
      value: this.policyStoreId,
      description: "Amazon Verified Permissions Policy Store ID",
    });

    new cdk.CfnOutput(this, "PolicyStoreArnOutput", {
      key: "PolicyStoreArn",
      value: this.policyStoreArn,
      description: "Amazon Verified Permissions Policy Store ARN",
    });
  }
}
