using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using Ext.Datagen.Vendor.GameTest;
using Robust.Shared.GameObjects;
using Robust.Shared.IoC;
using Robust.Shared.Prototypes;
using Robust.Shared.Serialization;
using Robust.Shared.Serialization.Manager;
using Robust.Shared.Serialization.Markdown;
using Robust.Shared.Serialization.Markdown.Validation;
using Robust.Shared.Serialization.Markdown.Value;
using Robust.Shared.Serialization.TypeSerializers.Interfaces;
using Robust.UnitTesting;
using YamlDotNet.Core;
using YamlDotNet.RepresentationModel;

namespace Ext.Datagen;

public sealed class DataGenerator : GameTest
{
    public DataGenerator(string exportDir)
    {
        Directory.CreateDirectory(exportDir);
        _clientPath = Path.Combine(exportDir, "client.yml");
        _serverPath = Path.Combine(exportDir, "server.yml");
    }

    // Roslyn is cooked and does not recognize 'Pair' as an instance field for some reason
    [SuppressMessage("Performance", "CA1822:Mark members as static")]
    public async Task RunForServer() => await RunGeneralized(Pair.Server, "server", _serverPath);

    [SuppressMessage("Performance", "CA1822:Mark members as static")]
    public async Task RunForClient() => await RunGeneralized(Pair.Client, "client", _clientPath);

    private const int DisplayCol1 = 0;
    private const int DisplayCol2 = 32;
    private const int FinalStop = 64;

    private static readonly string _column1 = $"\e[{DisplayCol1}G\e[35m";
    private static readonly string _column2 = $"\e[{DisplayCol2}G\e[36m";
    private static readonly string _final = $"\e[{FinalStop}G\e[0m";

    private volatile string _col1Content = "(client)";
    private volatile string _col2Content = "(server)";

    private static readonly Lock _outputLock = new();
    private readonly string _clientPath;
    private readonly string _serverPath;

    public void SetUpDisplay()
    {
        lock (_outputLock)
        {
            var output = Console.Out;
            // output.Write("\n");
            output.Write(_column1);
            output.Write(_col1Content);
            output.Write(_column2);
            output.Write(_col2Content);
            output.Write(_final);
            output.Flush();
        }
    }

    private void ClearLine()
    {
        lock (_outputLock)
        {
            var output = Console.Out;
            output.Write("\e[2K\e[0G\e[0m");
        }
    }

    private void UpdateDisplayClient(string msg)
    {
        lock (_outputLock)
        {
            msg = $"C/{msg}";
            var output = Console.Out;
            _col1Content = msg;
            output.Write(_column1);
            output.Write(msg.PadRight(DisplayCol2 - DisplayCol1 - 1));
            output.Write(_final);
            output.Flush();
        }
    }

    private void UpdateDisplayServer(string msg)
    {
        lock (_outputLock)
        {
            msg = $"S/{msg}";
            var output = Console.Out;
            _col2Content = msg;
            output.Write(_column2);
            output.Write(msg.PadRight(FinalStop - DisplayCol2 - 1));
            output.Write(_final);
            output.Flush();
        }
    }

    private void WriteLog(string content)
    {
        lock (_outputLock)
        {
            ClearLine();
            Console.Out.WriteLine(content);
            Console.Out.Flush();
            SetUpDisplay();
        }
    }

    private Task RunGeneralized(
        RobustIntegrationTest.IntegrationInstance instance,
        string context,
        string exportPath)
    {
        try
        {
            RunGeneralizedSync(instance, context, exportPath);
            return Task.CompletedTask;
        }
        catch (Exception exception)
        {
            return Task.FromException(exception);
        }
    }

    private void RunGeneralizedSync(RobustIntegrationTest.IntegrationInstance instance, string context,
        string exportPath)
    {
        Action<string> statusTarget = context == "client" ? UpdateDisplayClient : UpdateDisplayServer;
        var protoMgr = instance.ResolveDependency<IPrototypeManager>();
        var seriMgr = instance.ResolveDependency<ISerializationManager>();
        var seriCtx = new EntitylessContext(seriMgr);
        var allPrototypes = new YamlSequenceNode();
        foreach (var kindName in protoMgr.GetPrototypeKinds())
        {
            var kind = protoMgr.GetKindType(kindName);
            statusTarget(kindName);
            WriteLog($"{context}: {kind} ({kindName})");
            var i = 0;
            foreach (var proto in protoMgr.EnumeratePrototypes(kind))
            {
                i++;
                if (i % 50 == 0) statusTarget($"{kindName} ({i})");
                var nodeResult = seriMgr.WriteValue(kind, proto, true, seriCtx);
                // Attach type information again
                var yaml = nodeResult.ToYamlNode();
                if (yaml is YamlMappingNode mapping)
                    // Put the type at the top of the list of statements so that it looks nice at a glance
                    mapping.Children.Insert(0, "type", kindName);
                else
                    WriteLog($"{context}: \e[91mResult of serializing {kindName}:{proto.ID} is not a mapping\e[0m");

                allPrototypes.Add(yaml);
            }
        }

        statusTarget("Exporting...");
        using var outputFile = new StreamWriter(exportPath);
        var fullStream = new YamlStream {new YamlDocument(allPrototypes)};
        fullStream.Save(new YamlMappingFix(new Emitter(outputFile)), false);
        statusTarget("Done!");
    }

    // PrototypeSaveTest.TestEntityUidContext but it doesn't care
    public sealed class EntitylessContext : ISerializationContext, ITypeSerializer<EntityUid, ValueDataNode>
    {
        public SerializationManager.SerializerProvider SerializerProvider { get; }
        public bool WritingReadingPrototypes { get; set; }


        public EntitylessContext(ISerializationManager serMgr)
        {
            SerializerProvider = new SerializationManager.SerializerProvider(serMgr);
            SerializerProvider.RegisterSerializer(this);
        }

        public ValidationNode Validate(ISerializationManager serializationManager, ValueDataNode node,
            IDependencyCollection dependencies, ISerializationContext? context = null) =>
            new ValidatedValueNode(node);

        public EntityUid Read(ISerializationManager serializationManager, ValueDataNode node,
            IDependencyCollection dependencies,
            SerializationHookContext hookCtx, ISerializationContext? context = null,
            ISerializationManager.InstantiationDelegate<EntityUid>? instanceProvider = null) =>
            EntityUid.Parse(node.Value);

        public DataNode Write(ISerializationManager serializationManager, EntityUid value,
            IDependencyCollection dependencies,
            bool alwaysWrite = false, ISerializationContext? context = null)
            => new ValueDataNode(value.ToString());
    }
}
