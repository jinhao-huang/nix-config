{
  hostKeys,
  mkTailnetHost,
  reverseTunnels,
  sshKeys,
}:
let
  identities = {
    personal.publicKey = sshKeys.personal;
    cas.publicKey = sshKeys.cas;
  };
  r750xaTunnel = reverseTunnels.iscas-r750xa;
in
{
  aliyun-ecs = {
    settings = {
      HostName = mkTailnetHost "aliyun-ecs";
      User = "jinhaohuang";
      Port = 22;
      RemoteForward = [
        {
          bind.port = 6152;
          host = {
            address = "localhost";
            port = 6152;
          };
        }
        {
          bind.port = 6153;
          host = {
            address = "localhost";
            port = 6153;
          };
        }
      ];
    };
  };

  fn-evo2 = {
    settings = {
      HostName = mkTailnetHost "fn-evo2";
      User = "jinhaohuang";
      Port = 22;
    };
  };

  mac-mini = {
    settings = {
      HostName = mkTailnetHost "mac-mini";
      User = "jinhaohuang";
      Port = 22;
    };
  };

  macbook-air = {
    settings = {
      HostName = mkTailnetHost "macbook-air";
      User = "jinhaohuang";
      Port = 22;
    };
  };

  iscas-r750xa = {
    identity = identities.cas;
    hostKey = {
      alias = "iscas-r750xa";
      publicKeyFile = hostKeys.iscas-r750xa;
    };

    settings = {
      # RFC 6761 .invalid ensures fail-closed behavior if ProxyCommand is ignored.
      HostName = "iscas-r750xa.invalid";
      HostKeyAlias = "iscas-r750xa";
      User = "huangjh";
      Port = 22;
      ProxyCommand = "ssh -o ConnectTimeout=10 -W ${r750xaTunnel.socketPath} ${r750xaTunnel.relayHost}";
    };
  };

  iscas-r750xa-ts = {
    identity = identities.cas;

    settings = {
      HostName = mkTailnetHost "iscas-r750xa";
      HostKeyAlias = "iscas-r750xa";
      User = "huangjh";
      Port = 22;
    };
  };

  iscas-square = {
    identity = identities.cas;
    hostKey = {
      alias = "iscas-square";
      publicKeyFile = hostKeys.iscas-square;
    };

    settings = {
      HostName = "iscas-square.internal";
      HostKeyAlias = "iscas-square";
      User = "huangjh26";
      Port = 22;
    };
  };

  iscas-square-ts = {
    identity = identities.cas;

    settings = {
      HostName = mkTailnetHost "iscas-square";
      HostKeyAlias = "iscas-square";
      User = "huangjh26";
      Port = 22;
    };
  };

  zouter-hk = {
    identity = identities.personal;

    settings = {
      HostName = "zouter-hk.internal";
      User = "jinhaohuang";
      Port = 63872;
    };
  };

  zouter-slc = {
    identity = identities.personal;

    settings = {
      HostName = "zouter-slc.internal";
      User = "jinhaohuang";
      Port = 61120;
    };
  };
}
