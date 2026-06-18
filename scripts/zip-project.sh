#!/bin/bash

cd /home/ubuntu/ax-on-mastery
git config core.quotepath "false"
gig config core.precomposeunicode "true"
git ls-files | zip -@ ax-on-mastery.zip
