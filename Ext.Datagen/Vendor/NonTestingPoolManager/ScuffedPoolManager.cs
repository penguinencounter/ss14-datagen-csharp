using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using Content.IntegrationTests;
using Content.IntegrationTests.Pair;
using Robust.Shared.Timing;
using Robust.Shared.Utility;
using Robust.UnitTesting.Pool;

// ReSharper disable ConvertToAutoPropertyWithPrivateSetter

namespace Ext.Datagen.Vendor.NonTestingPoolManager;

public sealed class ScuffedPoolManager : BasePoolManager
{
    public static async Task<TestPair> GetServerClient
        (PoolSettings? settings = null, TextWriter? output = null) => await Instance.GetPair(settings);

    public static readonly ScuffedPoolManager Instance = new();

    private static int s_pairIdCounter = 0;
    private readonly Lock _pairLock = new();
    private bool _initialized;

    /// <summary>
    /// Set of all pairs, and whether they are currently in-use
    /// </summary>
    private readonly Dictionary<TestPair, bool> _pairs = new();

    private bool _dead;

    private Assembly[] _clientAssemblies = [];
    private Assembly[] _serverAssemblies = [];

    public override Assembly[] ClientAssemblies => _clientAssemblies;
    public override Assembly[] ServerAssemblies => _serverAssemblies;

    private static PairSettings s_defaultSettings => new();

    /// <summary>
    /// Initialize the pool manager. Override this to configure what assemblies should get loaded.
    /// </summary>
    public void Startup(params Assembly[] extraAssemblies)
    {
        // Take whatever the fork gives us, we don't really care (ex. Starlight changes these)
        DefaultCvars.AddRange(PoolManager.TestCvars);

        var shared = extraAssemblies
            .Append(typeof(Content.Shared.Entry.EntryPoint).Assembly)
            .Append(typeof(ScuffedPoolManager).Assembly)
            .ToArray();

        Startup([typeof(Content.Client.Entry.EntryPoint).Assembly],
            [typeof(Content.Server.Entry.EntryPoint).Assembly],
            shared);
    }

    private void Startup(Assembly[] clientAssemblies, Assembly[] serverAssemblies, Assembly[] sharedAssemblies)
    {
        if (_initialized)
            throw new InvalidOperationException("Already initialized");

        DebugTools.AssertEqual(clientAssemblies.Intersect(sharedAssemblies).Count(), 0);
        DebugTools.AssertEqual(serverAssemblies.Intersect(sharedAssemblies).Count(), 0);
        DebugTools.AssertEqual(serverAssemblies.Intersect(clientAssemblies).Count(), 0);

        _initialized = true;
        _clientAssemblies = [.. clientAssemblies, .. sharedAssemblies];
        _serverAssemblies = [.. serverAssemblies, .. sharedAssemblies];
    }

    /// <summary>
    /// This shuts down the pool, and disposes all the server/client pairs.
    /// This is a one time operation to be used when the testing program is exiting.
    /// </summary>
    public void Shutdown()
    {
        List<TestPair> localPairs;
        lock (_pairLock)
        {
            if (_dead)
                return;
            _dead = true;
            localPairs = [.. _pairs.Keys];
        }

        foreach (var pair in localPairs)
        {
            pair.Kill();
        }

        _initialized = false;
    }

    private void DieIfPoolFailure()
    {
        if (_dead)
        {
            // If Pairs is null, we ran out of time, we can't assume a test failed.
            // So we are going to tell it all future tests are a failure.
            throw new Exception("The pool was shut down");
        }
    }

    /// <summary>
    /// Used by TestPair after checking the server/client pair, Don't use this.
    /// </summary>
    internal override void Return(ITestPair pair)
    {
        lock (_pairLock)
        {
            // ReSharper disable once ConvertIfStatementToSwitchStatement
            if (pair.State == PairState.Dead)
                _pairs.Remove((TestPair) pair);
            else if (pair.State == PairState.Ready)
                _pairs[(TestPair) pair] = false;
            else
                throw new InvalidOperationException(
                    $"Attempted to return a pair in an invalid state. Pair: {pair.Id}. State: {pair.State}.");
        }
    }

    public async Task<TestPair> GetPair(
        PairSettings? settings = null,
        TextWriter? output = null
    )
    {
        if (!_initialized)
            throw new InvalidOperationException($"Pool manager has not been initialized");

        settings ??= s_defaultSettings;

        output ??= Console.Out;

        DieIfPoolFailure();
        var currentTestName = settings.TestName ?? "<unnamed>";
        var watch = new Stopwatch();
        TestPair? pair = null;
        watch.Start();
        try
        {
            // Just always make a new one
            pair = await CreateServerClientPair(settings, output);

            await output.WriteLineAsync(
                $"{nameof(GetPair)}: Retrieving pair {pair.Id} from pool took {watch.Elapsed.TotalMilliseconds} ms");

            await pair.AddToHistory(currentTestName);
            pair.ValidateSettings(settings);
            pair.ClearModifiedCvars();
            pair.Settings = settings;
            pair.SetupSeed();

            await output.WriteLineAsync(
                $"{nameof(GetPair)}: Returning pair {pair.Id} with client/server seeds: {pair.ClientSeed}/{pair.ServerSeed}");

            pair.Watch.Restart();
            return pair;
        }
        catch
        {
            if (pair == null) throw;

            try { await pair.KillAsync(); }
            catch (Exception cleanup) { await output.WriteLineAsync($"Acquisition shutdown: {cleanup}"); }
            finally { Return(pair); }

            throw;
        }
    }

    private async Task<TestPair> CreateServerClientPair(PairSettings settings, TextWriter output)
    {
        var id = Interlocked.Increment(ref s_pairIdCounter);
        var pair = new TestPair();

        TextWriter? gravestone = null;

        await pair.Init(id, this, settings, output, gravestone);
        pair.Use();
        await pair.RunTicksSync(5);
        await pair.SyncTicks(targetDelta: 1);
        return pair;
    }
}
