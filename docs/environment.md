# Environment

## cat /etc/fedora-release
~~~
Fedora release 44 (Forty Four)
~~~

## uname -r
~~~
7.3.8-200.fc44.x86_64
~~~

## podman --version
~~~
podman version 5.8.11
~~~

## nvidia-ctk --version
~~~
NVIDIA Container Toolkit CLI version 1.20.2
commit: adbd28c39b60f8eb7e03115b5ac61e58703f0ce7
~~~

## nvidia-ctk cdi list
~~~
time="2026-12-16T21:00:17+08:00" level=info msg="Found 3 CDI devices"
nvidia.com/gpu=0
nvidia.com/gpu=GPU-REDACTED
nvidia.com/gpu=all
~~~

## mokutil --sb-state
~~~
SecureBoot enabled
~~~

## NVIDIA module Secure Boot checks (2026-12-23)

Commands run on the Fedora host:

~~~
modinfo -F signer nvidia
fedora_1796056145_61a02713

rpm -q akmod-nvidia
akmod-nvidia-620.85.02-1.fc44.x86_64

mokutil --test-key /etc/pki/akmods/certs/public_key.der
Failed to open /etc/pki/akmods/certs/public_key.der
~~~

The subsequent check of `/etc/pki/akmods/certs/*.der` printed no results. The module reports a signer and `akmod-nvidia` is installed, but no certificate was found at the checked path and enrollment was not confirmed. The exact signing and enrollment steps are not known.

## hostnamectl | grep -i chassis
~~~
    Chassis: laptop 💻
   Chassis Asset Tag: No Asset Tag
~~~

## nvidia-smi --query-gpu=name,driver_version,memory.total,power.limit --format=csv
~~~
name, driver_version, memory.total [MiB], power.limit [W]
NVIDIA GeForce RTX 3050 6GB Laptop GPU, 620.85.02, 6144 MiB, [N/A]
~~~
