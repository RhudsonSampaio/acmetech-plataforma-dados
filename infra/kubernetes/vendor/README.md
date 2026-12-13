# Manifestos oficiais versionados

`calico-vxlan.yaml`: Calico 3.31.0, [fonte](https://raw.githubusercontent.com/projectcalico/calico/v3.31.0/manifests/calico-vxlan.yaml). Sem alteração do conteúdo.

`metrics-server.yaml`: Metrics Server 0.8.0, [fonte](https://github.com/kubernetes-sigs/metrics-server/releases/download/v0.8.0/components.yaml). Única adaptação: argumento `--kubelet-insecure-tls`, necessário aos certificados kubelet locais deste kind. Não utilizar essa exceção como configuração de produção.

Hashes dos arquivos utilizados:

- `calico-vxlan.yaml`: SHA-256 `0f7dc29b56dafe1d9566991d008a7944f5a319ab3e5fa9caccfb0d7d778fcdd7`.
- `metrics-server.yaml`: SHA-256 `37c5172b48a854516cf8eb1dbd96131d83be4f9a690928d9b66afdf22796bb78`.

Os projetos são distribuídos sob Apache License 2.0; ver [Calico](https://github.com/projectcalico/calico/blob/v3.31.0/LICENSE.md) e [Metrics Server](https://github.com/kubernetes-sigs/metrics-server/blob/v0.8.0/LICENSE). As versões de imagem permanecem explícitas nos manifestos.
