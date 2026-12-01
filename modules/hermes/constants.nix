let
  dashboardLoginRef = "pass://Dev/Hermes Dashboard";
in
{
  dashboardHttpsPort = 9119;
  dashboardBackendPort = 19119;
  modelKeyReferences = {
    DEEPSEEK_API_KEY = "pass://Dev/DeepSeek/API Key";
    MINIMAX_CN_API_KEY = "pass://Dev/MiniMax CN/Subscription Key";
  };
  dashboardAuthReferences = {
    HERMES_DASHBOARD_BASIC_AUTH_USERNAME = "${dashboardLoginRef}/Username";
    HERMES_DASHBOARD_BASIC_AUTH_PASSWORD = "${dashboardLoginRef}/Password";
  };
}
