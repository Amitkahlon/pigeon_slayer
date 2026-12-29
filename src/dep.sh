#!/usr/bin/env bash

cd "$(dirname "$0")"
make install && PI=root@10.10.0.17 ../deploy.sh