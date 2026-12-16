# The container harness's switch (the SDN platform design revision 6, section 15; test-only,
# never shipped): Open vSwitch from Ubuntu 24.04's own package (3.3.x, the lab's OVS hosts run
# 3.3.4), on its USERSPACE datapath only (datapath_type=netdev): no kernel module is loaded or
# needed, so the kernel datapath's GPLv2 code is never used (the operator, 2026-11-06). Its ports
# are OVS's own dummy and patch ports, so it needs no capability: the compose file drops them all.
#
# The install is tried three times (C2934): a security.ubuntu.com node answered 404 for packages
# its own index named (CI #2712 and #2714, 2026-12-16), so after a failed try the security pocket
# is fetched from archive.ubuntu.com, which carries the same pool, and the lists read again.
#
# The base image comes from mirror.gcr.io, the public pull-through cache of Docker Hub's library
# images, read without a login (C2934): Docker Hub's token service refused GitHub's runners on
# 2026-12-16 (401 "incorrect username or password", then 429, CI #2715 and #2716), and the
# mirror's digest for this tag was Docker Hub's own when compared that day.
FROM mirror.gcr.io/library/ubuntu:24.04
RUN for try in 1 2 3; do \
      apt-get update \
      && apt-get install -y --no-install-recommends openvswitch-switch \
      && break; \
      echo "harness: apt try $try of 3 failed; the security pocket from archive.ubuntu.com next"; \
      sed -i 's#http://security.ubuntu.com/ubuntu/#http://archive.ubuntu.com/ubuntu/#' \
        /etc/apt/sources.list.d/ubuntu.sources; \
      sleep 10; \
    done \
 && rm -rf /var/lib/apt/lists/* \
 && ovs-vswitchd --version
COPY ovs-start /usr/local/bin/ovs-start
COPY bridges.conf /etc/harness/bridges.conf
ENTRYPOINT ["/bin/sh", "/usr/local/bin/ovs-start"]
