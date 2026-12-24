using System;
using System.IO;
using System.Threading.Tasks;
using Ext.Datagen.Vendor.NonTestingPoolManager;

namespace Ext.Datagen;

internal static class Program
{
    public static async Task Main(string[] args)
    {
        if (args.Length == 0) throw new IndexOutOfRangeException("Specify output path as script argument");

        // Data generator is actually an Integration Test, so do Integration Test setup
        ScuffedPoolManager.Instance.Startup();

        DataGenerator testInstance = new(Path.GetFullPath(args[0]));
        await testInstance.DoSetup();

        testInstance.SetUpDisplay();

        await Task.WhenAll(
            Task.Run(testInstance.RunForClient),
            Task.Run(testInstance.RunForServer)
        );

        await testInstance.DoTeardown();

        ScuffedPoolManager.Instance.Shutdown();
    }
}
