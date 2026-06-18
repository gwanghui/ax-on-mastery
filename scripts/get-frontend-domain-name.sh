#!/bin/bash

# Get the user interface website domain name with CloudFormation name"AxOnMasteryStack".
aws cloudformation describe-stacks --stack-name AxOnMasteryStack --query "Stacks[0].Outputs[?OutputKey=='UserInterfaceDomainName'].OutputValue" --output text
