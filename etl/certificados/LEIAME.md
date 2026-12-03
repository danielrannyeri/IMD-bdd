# Certificado intermediário da RNP

`dados.ufrn.br` serve a cadeia **incompleta**: envia apenas o certificado da
folha, sem o intermediário que liga `*.ufrn.br` a uma raiz confiável.

Cadeia real:

```
*.ufrn.br
  └─ RNP ICPEdu GR46 OV TLS CA 2025   ← este arquivo, que o servidor não envia
       └─ GlobalSign Root R46          ← já presente em qualquer loja padrão
```

No Windows a verificação funciona mesmo assim, porque o sistema busca sozinho
o intermediário que falta a partir do endereço anunciado no certificado. O
Linux não faz isso, e por isso a carga falhava dentro do contêiner com
`unable to get local issuer certificate`.

A correção é apontar o pacote de certificados correto, nunca desligar a
verificação. O arquivo foi obtido do endereço que o próprio certificado da
UFRN informa no campo `caIssuers`:

    http://secure.globalsign.com/cacert/rnpicpedugr46ovtlsca2025.crt

**Validade: 19 de novembro de 2030.** Depois disso a carga volta a falhar com
erro de certificado, e o arquivo precisa ser trocado pelo novo intermediário.

Para conferir o conteúdo:

    openssl x509 -in rnp-icpedu-gr46-ov-tls-ca-2025.crt -noout -subject -issuer -enddate
