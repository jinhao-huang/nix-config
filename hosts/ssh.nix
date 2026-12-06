{ sshKeys }:
let
  tailnetDomain = "bison-agama.ts.net";
  tailnetHost = name: "${name}.${tailnetDomain}";
  identities = {
    personal.publicKey = sshKeys.personal;
    cas.publicKey = sshKeys.cas;
  };
in
{
  aliyun-ecs = {
    settings = {
      HostName = tailnetHost "aliyun-ecs";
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
      HostName = tailnetHost "fn-evo2";
      User = "jinhaohuang";
      Port = 22;
    };
  };

  mac-mini = {
    settings = {
      HostName = tailnetHost "mac-mini";
      User = "jinhaohuang";
      Port = 22;
    };
  };

  macbook-air = {
    settings = {
      HostName = tailnetHost "macbook-air";
      User = "jinhaohuang";
      Port = 22;
    };
  };

  iscas-r750xa = {
    identity = identities.cas;

    settings = {
      HostName = tailnetHost "iscas-r750xa";
      User = "huangjh";
      Port = 22;
    };
  };

  iscas-square = {
    identity = identities.cas;

    settings = {
      HostName = tailnetHost "iscas-square";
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
