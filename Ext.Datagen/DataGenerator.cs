using System;
using System.Diagnostics.CodeAnalysis;
using System.Threading.Tasks;
using Ext.Datagen.Vendor.GameTest;
using Robust.Shared.Prototypes;
using Robust.UnitTesting;

namespace Ext.Datagen;

public sealed class DataGenerator : GameTest
{
    // Roslyn is cooked and does not recognize 'Pair' as an instance field for some reason
    [SuppressMessage("Performance", "CA1822:Mark members as static")]
    public async Task RunForServer() => await RunGeneralized(Pair.Server, "server");

    [SuppressMessage("Performance", "CA1822:Mark members as static")]
    public async Task RunForClient() => await RunGeneralized(Pair.Client, "client");

    private async Task RunGeneralized(RobustIntegrationTest.IntegrationInstance instance, string context)
    {
        var protoMgr = instance.ResolveDependency<IPrototypeManager>();
        foreach (var kind in protoMgr.EnumeratePrototypeKinds())
        {
            Console.WriteLine("{0} : {1}", context, kind);
            foreach (var proto in protoMgr.EnumeratePrototypes(kind))
            {
                Console.WriteLine("{0} :   {1}", context, proto);
            }
        }
    }
}
