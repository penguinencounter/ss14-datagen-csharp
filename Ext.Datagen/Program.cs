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

        await Task.WhenAll(
            Task.Run(testInstance.RunForClient),
            Task.Run(testInstance.RunForServer)
        );

        await testInstance.DoTeardown();

        ScuffedPoolManager.Instance.Shutdown();
    }
}
