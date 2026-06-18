/**
 * This stack is responsible for setting up additional security configurations such as Amaaon Verified Permissions and others as needed.
 * It is designed to be modular and can be extended with more security features in the future.
 */

import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import { VerifiedPermissionsStack } from './avp/index';
import { Shared } from "../shared";
import { SystemConfig } from "../shared/types";

export interface SecurityAddonsStackProps extends cdk.StackProps {
  readonly config: SystemConfig;
  readonly shared: Shared;
}

export class SecurityAddonsStack extends Construct {
  constructor(
    private scope: Construct,
    id: string,
    propps: SecurityAddonsStackProps
  ) {
    super(scope, id);

    // Example config object, replace with your actual config as needed
    const avpConfig = {};

    // Instantiate VerifiedPermissionsStack
    new VerifiedPermissionsStack(this, 'VerifiedPermissions', {
      config: avpConfig,
    });
  }
}
