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
nvidia.com/gpu=GPU-cd43cde2-da9e-37d5-b215-32d1e698ea27
nvidia.com/gpu=all
~~~

## mokutil --sb-state
~~~
SecureBoot enabled
~~~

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
