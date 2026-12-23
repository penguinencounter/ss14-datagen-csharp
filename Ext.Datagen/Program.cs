using System.Threading.Tasks;
using Ext.Datagen.Vendor.NonTestingPoolManager;

namespace Ext.Datagen;

internal static class Program
{
    public static async Task Main(string[] args)
    {
        // Data generator is actually an Integration Test, so do Integration Test setup
        ScuffedPoolManager.Instance.Startup();

        DataGenerator testInstance = new();
        await testInstance.DoSetup();

        await testInstance.RunForClient();
        await testInstance.RunForServer();

        await testInstance.DoTeardown();

        ScuffedPoolManager.Instance.Shutdown();
    }
}
