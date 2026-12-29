#!/usr/bin/env bash
# 限 Actions 临时运行机。仅提取代理程序，避免启动系统的公网监听服务。
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
mkdir "$RUNNER_TEMP/release-nginx"
cd "$RUNNER_TEMP/release-nginx"
sudo apt-get -o Acquire::Retries=3 update -qq
apt-get -o Acquire::Retries=3 download nginx
dpkg-deb --extract nginx_*.deb .
test -x usr/sbin/nginx
echo "$PWD/usr/sbin" >> "$GITHUB_PATH"
echo '127.0.0.1 funfleet.test' | sudo tee -a /etc/hosts
